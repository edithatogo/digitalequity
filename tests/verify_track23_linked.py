# SPDX-License-Identifier: Apache-2.0
"""Compare the two synthetic games with Voiage's Rust and Python providers."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

if sys.version_info[:3] != (3, 15, 1) or not __debug__:
    raise SystemExit("use Python 3.15.1 with assertions enabled")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from frontier import credal_information as link
from frontier import paignia_credal_cofunding as pg
from frontier import sequential_exchange as wire
from frontier import voiage_provider as provider

SOURCES = (
    "frontier/percolation_robust_voi.py",
    "tests/test_track23_percolation_robust_voi.py",
    "frontier/credal_information.py",
    "tests/test_track23_credal_information.py",
    "Cargo.toml",
    "Cargo.lock",
    "frontier/voiage_sequential.rs",
    "frontier/sequential-exchange.schema.json",
    "frontier/sequential_exchange.py",
    "tests/test_track23_sequential_exchange.py",
    "tests/verify_track23_linked.py",
    "frontier/paignia_provider.py",
    "frontier/paignia_credal_cofunding.py",
    "frontier/paignia-exchange.schema.json",
    "frontier/paignia_exchange.py",
    "frontier/paignia_solve.rs",
    "frontier/paignia_io.rs",
    "frontier/voiage_provider.py",
    "frontier/voiage_decision_analytics.py",
    "frontier/voiage-exchange.schema.json",
    "frontier/provider_ipc.py",
    "tests/interop/record_parity.sh",
    ".github/workflows/track20-dapane-discount-receiving.yml",
)


def rejects(binary, request, reply):
    def mutate(body):
        for i in range(len(body)):
            yield body[:i] + bytes([body[i] ^ 1]) + body[i+1:]

    def denied(packet, *args):
        result = subprocess.run([binary, *args], input=packet, capture_output=True, timeout=5)
        assert result.returncode == 1 and not result.stdout
        assert result.stderr == b'Error: "unverified information study"\n'

    for changed in mutate(request):
        denied(changed)
    denied(request, "unexpected")
    line, body = request.split(b"\n", 1)
    for payload in (body[:-1], body+body, body+body[-8:], body+b"x", body[:500]+b"x"+body[501:]):
        head = dict(json.loads(line), request_sha256=wire.digest(payload), ipc_sha256=wire.digest(payload))
        denied(link._encode(head) + b"\n" + payload)

    def invalid(packet):
        try:
            wire.response(request, packet)
        except ValueError:
            return
        raise AssertionError("accepted changed results")

    for changed in mutate(reply):
        invalid(changed)
    line, body = reply.split(b"\n", 1)
    for payload in (body+body, body[:-8], body+body[-8:], body+b"x"+body[-8:]):
        head = dict(json.loads(line), ipc_sha256=wire.digest(payload))
        invalid(link._encode(head) + b"\n" + payload)
    return {"requests": len(request)+6, "replies": len(reply)+4}


def changed_values(request, reply, cases, enclosures):
    """An intact stream manifest alone cannot establish the values."""
    import pyarrow as pa

    body = reply.split(b"\n", 1)[1]
    rows = pa.ipc.open_stream(body).read_all().to_pylist()
    original = wire.digest(request.split(b"\n", 1)[1])
    refused = 0
    for i, row in enumerate(rows):
        for key in ("current", "expected", "evsi"):
            changed = rows.copy()
            changed[i] = row | {key: "19/2"}
            data = wire.stream(pa.Table.from_pylist(changed, wire.layout(True)))
            packet = wire.envelope(data, 6, original) + b"\n" + data
            parsed = wire.response(request, packet)
            assert parsed[i//3][i%3][key] == "19/2"
            try:
                link.compare_information(cases[i//3], parsed[i//3], enclosures[i//3])
            except ValueError:
                refused += 1
                continue
            raise AssertionError("changed gross result was accepted")
    assert refused == 18
    return refused


def verify(paignia, uogto, voiage):
    assert wire.PIN == provider.PIN
    evaluate = provider.evaluator(voiage)
    report = pg.run_cofunding_pipeline(paignia_root=paignia, uogto_root=uogto, grid_divisions=link.GRID)
    assert report["provider_execution"]["mode"] == "paignia_solve_and_io"
    assert report["synthetic_demonstration"] is True and report["analytical_admission"] is False
    assert set(report["games"]) == set(link.ENCLOSURES)
    names = sorted(report["games"])
    enclosures = [report["games"][name]["credal_nash_enclosure"] for name in names]
    designs = [link.design(name, box) for name, box in zip(names, enclosures, strict=True)]
    studies = [{key: case["study"][key] for key in ("prior", "payoffs", "signals")} for case in designs]
    data = wire.request(studies)
    with TemporaryDirectory() as folder:
        binary = wire.build(voiage, Path(folder))
        raw = subprocess.check_output([binary], input=data, timeout=30)
        assert raw == subprocess.check_output([binary], input=data, timeout=30)
        results = wire.response(data, raw)
        for case, rows, box in zip(designs, results, enclosures, strict=True):
            link.compare_information(case, rows, box)
        refused = rejects(binary, data, raw)
        refused["numeric_replies"] = changed_values(data, raw, designs, enclosures)
        for case, rows in zip(designs, results, strict=True):
            case["voiage_gross"] = rows

    points = [point for case in designs for point in case["corners"]]
    queries = [dict(baseline_health=[4, 4], intervention_health=pair, group_labels=["row", "column"],
                    group_weights=[.5, .5], atkinson_epsilon=1., kolm_alpha=.5) for pair in points]
    grid = {"grid": queries}
    first = evaluate("dcea_grid", grid)
    assert link._encode(first) == link._encode(evaluate("dcea_grid", grid))
    reports = provider.verified_grid(queries, first)
    welfare = [link.check_welfare(point, entry) for point, entry in zip(points, reports, strict=True)]
    assert len(welfare) == 8
    for i, case in enumerate(designs):
        values = welfare[4*i:4*i+4]
        case["welfare"] = values
        case["welfare_regret"] = {
            key: link.voi.minimax_regret_decision({
                "fallback": {"outer_box": (4, 4)},
                "agreement": {"outer_box": (values[0][key], values[3][key])},
            }) for key in ("atkinson", "kolm")
        }
        assert all(item["recommended_strategy"] == "agreement" for item in case["welfare_regret"].values())

    consumer = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).decode().strip()
    return dict(status="passed", slice_id=link.voi.SLICE_ID, country="AU", synthetic=True,
                consumer_revision=consumer, source_sha256={p: wire.digest((ROOT / p).read_bytes()) for p in SOURCES},
                epistemic_class="modelled_scenario", empirical_admission=False, empirical_design_accepted=False,
                public_promotion_hold=True, care_approval=False, publication_authorised=False, emails_sent=0,
                track_11_causal_status="not_estimable", track_11_economic_status="not_estimable",
                economic_model_accepted=False, causal_effect=None, qaly_gain=None, icer=None,
                game_sha256=report["deterministic_replay_sha256"], uogto=report["provider_execution"],
                provider_pins=report["provider_pins"], voiage=provider.RUNTIME, rust_lock_sha256=wire.LOCK,
                request_sha256=wire.digest(data), reply_sha256=wire.digest(raw), refused=refused,
                welfare_sha256=wire.digest(link._encode(first)), cases=designs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for role in ("paignia", "uogto", "voiage"):
        parser.add_argument("--" + role, type=Path, required=True)
    args = vars(parser.parse_args())
    result = verify(**args)
    body = json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n"
    second = verify(**args)
    assert body == json.dumps(second, sort_keys=True, indent=2, allow_nan=False) + "\n"
    fields = [result[key] for key in ("game_sha256", "request_sha256", "reply_sha256", "welfare_sha256")]
    stable = {k: v for k, v in result.items() if k not in ("consumer_revision", "source_sha256")}
    print("Linked values", wire.digest(link._encode(stable)), len(body.encode()), file=sys.stderr)
    print("Checked linked information", wire.digest(body.encode()), *fields,
          result["refused"]["requests"], result["refused"]["replies"],
          result["refused"]["numeric_replies"], file=sys.stderr)
    sys.stdout.write(body)

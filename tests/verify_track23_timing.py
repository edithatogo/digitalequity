# SPDX-License-Identifier: Apache-2.0
"""Independently score the decisions in two fixed, synthetic games."""
import argparse
from collections import Counter
from fractions import Fraction as F
from functools import cache
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

if sys.version_info[:3] != (3, 15, 1) or not __debug__:
    raise SystemExit("use Python 3.15.1 with assertions enabled")

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
import verify_track23_linked as linked
from frontier import dapane_adapter as dapane

SIZE = 17105
VALUES = "e995e373e679b72979fe930c1eadd1809a6cddf83949fbcbfb6a08e877a0faad"
GAMES = {
    "commonwealth_state_cost_shifting": (160, 576, 608, 1024),
    "mbsp_uomo_coinvestment_disclosure": (373, 636, 697, 960),
}
STREAMS = ((0, 0), (8, 0), (8, 8), (8, 16), (0, 0, 1))


def require(condition):
    if not condition:
        raise ValueError("unverified study timing")


def formatted(record):
    return (json.dumps(record, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def digest(raw):
    return sha256(raw).hexdigest()


@cache
def checkout():
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).decode().strip()


def inputs(raw):
    require(type(raw) is bytes and len(raw) == SIZE)
    try:
        doc = json.loads(raw)
        require(type(doc) is dict and formatted(doc) == raw)
        require(doc.pop("consumer_revision") == checkout())
        hashes = doc.pop("source_sha256")
        require(digest(json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()) == VALUES)
        require(hashes == {p: digest((ROOT / p).read_bytes()) for p in linked.SOURCES})
        require([case["game"] for case in doc["cases"]] == list(GAMES))
        return doc["cases"]
    except (KeyError, TypeError, RecursionError) as exc:
        raise ValueError("unverified study input") from exc


def verify_prices(pv):
    require(type(pv) is dict and len(pv) == len(STREAMS))
    for stream, value in pv.items():
        require(type(stream) is tuple and all(type(n) is int for n in stream) and stream in STREAMS)
        require(type(value) is F and value == sum(n * F(20, 21)**i for i, n in enumerate(stream)))


def stop(action, mass):
    return dict(choice="stop", mass=str(mass), action=action)


def policies():
    for action in (0, 1):
        yield (0, 0), stop(action, 1)
    branches = [stop(a, F(1, 2)) for a in range(2)]
    for pair in product(range(2), repeat=2):
        branches.append(dict(choice="sample", mass="1/2",
                             children=[stop(a, F(1, 4)) for a in pair]))
    for pair in product(branches, repeat=2):
        charge = 8 * sum(b["choice"] == "sample" for b in pair)
        yield (8, charge), dict(choice="sample", mass="1", children=list(pair))


def compare_case(case, pv):
    verify_prices(pv)
    study = case["study"]
    scores = tuple(row[1] for row in study["payoffs"])
    expected = dict(prior=[1]*4, payoffs=[[512, p] for p in map(int, scores)],
                    signals=[[[3, 1], [3, 1], [1, 3], [1, 3]], [[1, 0], [0, 1], [1, 0], [0, 1]]],
                    costs=[8, 16], rate_bps=500)
    require(scores in GAMES.values() and formatted(study) == formatted(expected))
    # Four equally probable copies per state. In the last copy only,
    # the first observation incorrectly identifies the pair.
    def terminal(tree):
        total = 0
        for i, score in enumerate(scores):
            for j in range(4):
                branch = tree
                for outcome in ((i // 2) ^ int(j == 3), i % 2):
                    if branch["choice"] == "stop":
                        break
                    branch = branch["children"][outcome]
                total += (512, score)[branch["action"]]
        return F(total, 16)

    baseline = max(F(512), F(sum(scores), 4))
    perfect = F(sum(max(512, x) for x in scores), 4)
    counted = Counter()
    best = {}
    paid = []
    for stream, tree in policies():
        counted[stream] += 1
        gain = terminal(tree) - baseline
        net = gain * pv[0, 0, 1] - pv[stream]
        if stream != (0, 0):
            paid.append(net)
        # The first maximum gives the lower action on a tie.
        if stream not in best or net > best[stream][0]:
            best[stream] = (net, gain, tree)
    counts = [counted[stream] for stream in STREAMS[:-1]]
    require(counts == [2, 4, 16, 16])
    winner = max(best, key=lambda k: best[k][0])
    optimum, _, tree = best[winner]

    def summary(stream):
        net, gain, _ = best[stream]
        return dict(evsi=str(gain), cost_pv=str(pv[stream]), net_pv=str(net))

    fixed = ((0, 0), (8, 0), (8, 16))
    rows = [dict(studies=i, **summary(k)) for i, k in enumerate(fixed)]
    ref = case["reference"]
    require(ref["current_value"] == str(baseline) and ref["evpi"] == str(perfect - baseline))
    require(formatted(ref["fixed"]) == formatted(rows))
    require(formatted(ref["adaptive"]) == formatted(dict(tree=tree, **summary(winner))))
    require([row["evsi"] for row in case["voiage_gross"]] == [row["evsi"] for row in rows])
    precommitted = max(best[k][0] for k in fixed)
    return dict(policies=sum(counts), cost_counts=counts, best_net=str(optimum), best_paid=str(max(paid)),
                best_fixed=str(precommitted), chosen_charges=list(winner), gain_over_fixed=str(optimum - precommitted),
                tree=tree, prefixes=rows)


def prices():
    present = {}
    for stream in STREAMS:
        report = dapane.discount_cash_flows(
            list(map(str, stream)), real_rate="0.05", timing="start_of_year", scale=8)
        pair = report["present_value_rational"]
        value = dapane.parse_exact_fraction(pair)
        require(pair == dict(numerator=str(value.numerator), denominator=str(value.denominator)))
        require(report["present_value_exact"] == dapane.format_exact_fraction(value))
        present[stream] = value
    verify_prices(present)
    return present


def replay(raw):
    cases = inputs(raw)
    pv = prices()
    return {case["game"]: compare_case(case, pv) for case in cases}


def verify(raw):
    first = replay(raw)
    require(formatted(first) == formatted(replay(raw)))
    for i in range(len(raw)):
        try:
            inputs(raw[:i] + bytes([raw[i] ^ 1]) + raw[i+1:])
        except ValueError:
            continue
        raise AssertionError("accepted an altered game")
    _, binary = dapane.provider_identity(None, None)
    scripts = ("tests/verify_track23_timing.py", "tests/test_track23_timing.py",
               "frontier/dapane_adapter.py", "frontier/dapane_exchange.py", "frontier/dapane-exchange.schema.json")
    return dict(status="passed", consumer_revision=checkout(),
                source_sha256={p: digest((ROOT / p).read_bytes()) for p in (*linked.SOURCES, *scripts)},
                linked_sha256=digest(raw), linked_values_sha256=VALUES, changed_inputs_refused=len(raw),
                dapane_revision=dapane.DAPANE_PINNED_REVISION, binary_sha256=binary, rate_bps=500,
                valuations_per_run=len(STREAMS), repeats=2, games=first,
                slice_id=linked.link.voi.SLICE_ID, country="AU", domain="hypothetical_utility_only",
                epistemic_class="modelled_scenario", synthetic=True,
                empirical_admission=False, empirical_design_accepted=False, care_approval=False,
                public_promotion_hold=True, publication_authorised=False, emails_sent=0,
                track_11_causal_status="not_estimable", track_11_economic_status="not_estimable",
                economic_model_accepted=False, causal_effect=None, qaly_gain=None, icer=None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--linked", type=Path, required=True)
    path = parser.parse_args().linked
    require(path.is_file() and not path.is_symlink() and path.stat().st_size == SIZE)
    with path.open("rb") as handle:
        result = verify(handle.read(SIZE + 1))
    body = formatted(result)
    rows = list(result["games"].values())
    print("Checked study timing", digest(body), result["linked_sha256"], result["binary_sha256"],
          digest(formatted(result["games"])), result["changed_inputs_refused"],
          sum(t["policies"] for t in rows), *(t["best_net"] for t in rows),
          *(t["gain_over_fixed"] for t in rows), file=sys.stderr)
    sys.stdout.buffer.write(body)

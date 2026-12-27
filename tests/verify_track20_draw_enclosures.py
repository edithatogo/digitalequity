# SPDX-License-Identifier: Apache-2.0
"""Pair invented interval draws with exact two-player payoff bounds and welfare."""
import argparse
from collections import Counter
from fractions import Fraction
from itertools import product
import json
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve()
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE.parent), str(ROOT)]
import verify_track20_draws as draws
from verify_track20_cohort import check, digest, encode, stamp
from frontier import paignia_provider as games, voiage_provider as voi


def vertices(k):
    """One transfer links both players. Their best actions are strict throughout."""
    check(type(k) is int and 111 <= k <= 818 and k != 500, "unsupported share")
    row, col = (0, 1) if k > 500 else (1, 0)
    return [dict(row_payoffs=[[2000+k+t-80*(i != row)] * 2 for i in range(2)],
                 column_payoffs=[[3000-k-t-40*(j != col) for j in range(2)] for _ in range(2)])
            for t in (24, -24)]


def control(k):
    # Only the corner cell contains the two dominant actions. Playing
    # the other action with probability 1/4 costs 20 or 10, respectively.
    def interval(lo, hi):
        def exact(z):
            return f"{z.numerator}/{z.denominator}"
        return dict(lower=float(lo), upper=float(hi), lower_exact=exact(lo), upper_exact=exact(hi))

    upper, lower = interval(Fraction(3, 4), 1), interval(0, Fraction(1, 4))
    return dict(method="paignia/credal-nash-2x2-outer-enclosure", grid_divisions=4, total_cells=16,
                retained_cells=1, vertex_count=2, max_deviation_gain=20., max_deviation_gain_exact="20/1",
                first_action_shares=dict(row=upper if k > 500 else lower, column=lower if k > 500 else upper),
                payoffs=dict(row=interval(1956+k, 2024+k), column=interval(2966-k, 3024-k)))


def checked(k, enclosure):
    check(encode(enclosure) == encode(control(k)), "different marginal enclosure")
    endpoints = [(k+2024, 2976-k), (k+1976, 3024-k)]
    axes = [[int(Fraction(enclosure["payoffs"][s][edge])) for edge in ("lower_exact", "upper_exact")]
            for s in ("row", "column")]
    corners = list(product(*axes))
    check(all(sum(pair) == 5000 for pair in endpoints) and all(sum(pair) != 5000 for pair in corners),
          "marginal box and shared transfer disagree")
    return endpoints + corners


def direction(k, pair):
    # Compare the weighted mean and the thousandth power of the weighted
    # geometric mean with the same baseline, using integers throughout.
    a, b = pair
    def sign(n):
        return int(n > 0) - int(n < 0)
    return (sign(k*a + (1000-k)*b - 2500000), sign(a**k * b**(1000-k) - 2500**1000))


def census():
    counts = Counter()
    summaries = []
    for k in range(111, 819):
        if k == 500:
            continue
        points = checked(k, control(k))
        changes = [direction(k, p) for p in points]
        counts.update(changes)
        indices = [3, 0] if k > 500 else [0, 3]
        summaries.append([[k, 1, *indices, points[2][0], points[5][0], points[2][1], points[5][1], 20],
                          [f"{a},{b}" for a, b in changes]])
    check(stamp(summaries) == "81d6776cd2bec5f21f0cf1930f48f95aaa500b2810ec627a3470b88ce12d8724", "different exhaustive oracle")
    return dict(cases=counts.total(), gains=counts[1, 1], losses=counts[-1, -1],
                reversals=counts[1, -1], ties=counts[0, 0])


def query(i, k, pair):
    return dict(group_labels=[f"row-{i}", f"column-{i}"], group_weights=[k, 1000-k],
                baseline_health=[2.5, 2.5], intervention_health=[a/1000 for a in pair],
                atkinson_epsilon=1., kolm_alpha=.1)


def compare(req, result, k, pair):
    """Check the Atkinson endpoints only, including the two exact ties."""
    check(result["analysis_type"] == "dcea_atkinson_kolm"
          and result["group_labels"] == req["group_labels"], "changed decision groups")
    for key in ("atkinson_epsilon", "kolm_alpha"):
        draws.check_number(result[key], req[key])
    p = k/1000
    for value, expected in zip(result["group_weights"], (p, 1-p), strict=True):
        draws.check_number(value, expected)
    x, y = pair
    average = (k*x + (1000-k)*y)/1000000
    welfare = math.exp(p*math.log(x/1000) + (1-p)*math.log(y/1000))
    for arm, level, ede in (("baseline", 2.5, 2.5), ("intervention", average, welfare)):
        draws.check_number(result[arm]["mean_health"], level)
        draws.check_number(result[arm]["atkinson_edeh"], ede)
        draws.check_number(result[arm]["atkinson_inequality_index"], 1 - ede/level)

    def difference(name):
        return result["intervention"][name] - result["baseline"][name]

    mean, change = difference("mean_health"), difference("atkinson_edeh")
    for field, expected in (("mean_health", mean), ("atkinson_edeh", change),
                            ("atkinson_equity", change-mean)):
        delta = result["delta_" + field]
        check(type(delta) in (int, float) and delta == expected, "inconsistent paired difference")
    signs = tuple(0 if abs(v) <= 1e-11 else (1 if v > 0 else -1) for v in (mean, change))
    check(signs == direction(k, pair), "different utility ranking")
    return signs


def consume(response, held, compare_games):
    check(type(held) is bool, "protection status required")
    if held:
        check(draws.unpack(response, True) is None, "protected rows cannot enter a game")
        return None
    rows, manifest = draws.exchange(response)
    check(stamp(manifest) == "50bd5ea9769182025bf46ebc0c2fe11ee7f47f903e67006ab5af32a5a472049e", "different weight manifest")
    return compare_games(rows)


def decisions(rows, work, evaluate):
    # Independently verify the priority decision and nearest-thousandth
    # rounding for each draw, including the two boundary checks.
    gate, ids = draws.gate(rows)
    check(ids == list(range(2, draws.N)), "changed decision cases")
    targets, records, queries = [], [], []
    for i, row in enumerate(rows):
        a, b = Fraction(row["a"]), Fraction(row["b"])
        k = round(1000*a/(a+b))
        if i >= 2:
            check(gate["nb_matrix"][i-2] == [0, 2*k-1000], "different group share")
        case = vertices(k)
        bound = games.enclose(work, case, 4)
        points = checked(k, bound)
        block = [query(i, k, pair) for pair in points]
        records.append([i, k, stamp(case), stamp(bound), stamp(block)])
        targets.extend((k, j, pair) for j, pair in enumerate(points))
        queries.extend(block)
    check(len(queries) == 204 and len(set(map(stamp, queries))) == 204, "ambiguous welfare grid")
    check(stamp(records) == "97052b0db825762a0be4d93a1401b1546a12f94959da621f5093bcd8718381fe"
          and stamp(queries) == "6c2097b48d713d7bf4a5dc7a5d901a8cefd5e253b36e133a403eaca41c23cc83",
          "changed paired games or weights")
    reply = evaluate("dcea_grid", {"grid": queries})
    results = voi.verified_grid(queries, reply)
    joint, outer, altered = Counter(), Counter(), 0
    for n, ((k, j, pair), request, result) in enumerate(zip(targets, queries, results, strict=True)):
        signs = compare(request, result, k, pair)
        counts = joint if j < 2 else outer
        counts[signs] += 1
        # Bypass the outer identity check deliberately here. A different
        # payoff comparison must also fail on its numerical content.
        other = results[n-j + (j+1) % 6]
        try:
            compare(request, other, k, pair)
        except ValueError:
            altered += 1
        else:
            raise AssertionError("accepted another profile from the same draw")

    def bins(table, total):
        summary = [table[1, 1], table[-1, -1], table[1, -1], table[0, 0]]
        check(sum(summary) == total, "incomplete paired classifications")
        return summary

    return dict(comparison_sha256=stamp(records), grid_sha256=stamp(queries), reply_sha256=stamp(reply),
                endpoint_counts=bins(joint, 68), box_counts=bins(outer, 136), substituted_results_refused=altered)


def replay(engine, work, evaluate):
    messages = []
    def sample(held):
        return draws.households.call(draws.cohort.PINS, messages, engine,
                                     "synthesize_credal_ensemble_json", *draws.ensemble_request(held))

    def compare_games(rows):
        return decisions(rows, work, evaluate)

    check(consume(sample(True), True, compare_games) is None, "unexpected protected comparison")
    response = sample(False)
    check(stamp(messages) == "c79e3468de09cda73e4bc6c365df79b0f9c133aa94a386a95bca26567d03d587", "different interval calls")
    return consume(response, False, compare_games)


def verify(options):
    check(sys.version_info[:3] == (3, 15, 1) and sys.flags.isolated, "requires isolated Python 3.15.1")
    revision = draws.cohort.revision(ROOT)
    sources = {}
    for name in (
        "tests/verify_track20_draw_enclosures.py",
        "tests/test_track20_draw_enclosures.py",
        "tests/verify_track20_draws.py",
        "tests/interop/draws.schema.json",
        "tests/verify_track20_cohort.py",
        "tests/interop/households.py",
        "tests/interop/households.schema.json",
        "frontier/provider_ipc.py",
        "frontier/paignia_credal_cofunding.py",
        "frontier/paignia_provider.py",
        "frontier/paignia_exchange.py",
        "frontier/paignia_solve.rs",
        "frontier/paignia_io.rs",
        "frontier/paignia-exchange.schema.json",
        "frontier/voiage_provider.py",
        "frontier/voiage-exchange.schema.json",
        "tests/interop/record_parity.sh",
        ".github/workflows/track20-dapane-discount-receiving.yml",
    ):
        data = subprocess.check_output(["git", "show", revision+":"+name], cwd=ROOT)
        check((ROOT/name).read_bytes() == data, "uncommitted experiment")
        sources[name] = digest(data)
    root = options.provider_root.resolve()
    evaluate = voi.evaluator(options.voiage_root)
    with TemporaryDirectory() as folder, games.workspace(options.paignia, options.uogto) as work:
        engine = draws.cohort.build("populate", root, Path(folder))
        result = replay(engine, work, evaluate)
        check(result == replay(engine, work, evaluate), "different comparison on replay")
        draws.cohort.check_tree(root / "populate", draws.cohort.PINS["populate"])
    revision_p, lock = draws.cohort.PINS["populate"]
    return dict(status="passed", slice_id="TRACK-20-PR-3", scope="paired_weight_games", country="AU",
                synthetic=True, public_promotion_hold=True, publication_authorised=False, care_approval=False,
                empirical_admission=False, economic_model_accepted=False, empirical_design_accepted=False,
                track_11_causal_status="not_estimable", track_11_economic_status="not_estimable",
                qaly_gain=None, icer=None, causal_effect=None, epistemic_class="modelled_scenario",
                joint_attainability_claimed=False, mirror_retired=False, emails_sent=0,
                consumer_revision=revision, source_sha256=sources, consumer_python="3.15.1",
                rustc="1.100.1", pyarrow="27.0.0", populate=revision_p, populate_lock=lock,
                voiage=voi.RUNTIME, paignia=games.pg.PAIGNIA_PINNED_REVISION,
                uogto=games.pg.UOGTO_PINNED_REVISION, replays=2,
                draws_sha256=draws.DRAWS, held_draws_sha256=draws.HELD,
                held_games=0, games=34, endpoints=68, outer_points=136, exhaustive=census(), **result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    for flag in ("paignia", "uogto", "provider-root", "voiage-root"):
        parser.add_argument("--" + flag, type=Path, required=True)
    parser.add_argument("--offline", action="store_true", required=True)
    result = verify(parser.parse_args())
    data = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    print("Checked draw games", digest(data), result["comparison_sha256"], result["grid_sha256"],
          result["reply_sha256"], *result["endpoint_counts"], *result["box_counts"],
          result["substituted_results_refused"], file=sys.stderr)
    sys.stdout.buffer.write(data)

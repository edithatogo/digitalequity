# SPDX-License-Identifier: Apache-2.0
"""Study 07. Compare two partitions of the same four invented draws."""
import argparse
from copy import deepcopy
from decimal import Context, Decimal, localcontext
from hashlib import sha256
from fractions import Fraction as F
from itertools import product
import json
import math
import os
import subprocess
from pathlib import Path
import sys
from typing import NamedTuple

HERE = Path(__file__).resolve()
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from frontier import dapane_adapter as ledger, voiage_provider as provider
from frontier.dapane_adapter import require


class Cell(NamedTuple):
    context: str
    remoteness: str
    size: int
    health: F
    share: F
    tenths: tuple
    suppressed: bool = False
    protected: bool = False


class Cost(NamedTuple):
    health: int
    project: int


class Case(NamedTuple):
    sizes: tuple
    base: tuple
    gross: tuple
    net: tuple
    after: tuple
    value: F


CELLS = (
    Cell("a", "x", 30, F(2, 5), F(3, 10), (-2, 28, 0, 10)),
    Cell("a", "y", 30, F(2, 5), F(5, 10), (-2, 4, 0, 20)),
    Cell("b", "x", 20, F(4, 5), F(1, 10), (22, 1, 5, -7)),
    Cell("b", "y", 20, F(4, 5), F(1, 10), (22, 7, 5, -3)),
)
PARTITIONS = {"context": ("a", "b"), "remoteness": ("x", "y")}
SCHEMES = ("fixture", "population")
VALUE = 15000
DISPLACEMENT = 10000


def cases(cells, cost):
    """Displace health resources only. Monetary value uses the undisplaced gains."""
    require(type(cost) is Cost and all(type(n) is int and n >= 0 for n in cost), "invalid resources")
    require(type(cells) is tuple and len(cells) == 4 and all(type(c) is Cell for c in cells),
            "incomplete synthetic frame")
    require(all(type(v) is bool for c in cells for v in (c.protected, c.suppressed)), "invalid hold")
    if any(c.protected or c.suppressed for c in cells):
        return None
    require({c[:2] for c in cells} == set(product(*PARTITIONS.values())), "incompatible partitions")
    for c in cells:
        require(type(c.size) is int and c.size > 0 and type(c.health) is F and c.health > 0
                and type(c.share) is F and c.share >= 0 and type(c.tenths) is tuple
                and len(c.tenths) == 4 and all(type(x) is int for x in c.tenths), "invalid support")
    require(sum(c.share for c in cells) == 1, "incomplete displacement")
    total = sum(c.size for c in cells)
    displaced = F(cost.health, DISPLACEMENT)
    for cell in cells:
        for share, increment in product((cell.share, F(cell.size, total)), cell.tenths):
            require(cell.health * cell.size + F(increment, 10) - displaced * share > 0,
                    "nonpositive cell health")
    result = {}
    for partition, labels in PARTITIONS.items():
        groups = [[c for c in cells if getattr(c, partition) == label] for label in labels]
        sizes = tuple(sum(c.size for c in group) for group in groups)
        base = tuple(sum(c.size * c.health for c in group) / n for group, n in zip(groups, sizes, strict=True))
        for scheme, draw in product(SCHEMES, range(4)):
            gross = tuple(sum(F(c.tenths[draw], 10) for c in group) for group in groups)
            shares = (tuple(sum(c.share for c in group) for group in groups) if scheme == "fixture"
                      else tuple(F(n, total) for n in sizes))
            net = tuple(q - s * displaced for q, s in zip(gross, shares, strict=True))
            after = tuple(b + d/n for b, d, n in zip(base, net, sizes, strict=True))
            require(min(after) > 0, "nonpositive intervention health")
            require(sum((y - x) * n for y, x, n in zip(after, base, sizes, strict=True))
                    == sum(gross) - displaced, "lost displacement")
            value = VALUE * sum(gross) - cost.health - cost.project
            result[partition, scheme, draw] = Case(sizes, base, gross, net, after, value)
    return result


def decimal(x):
    return Decimal(x.numerator) / Decimal(x.denominator)


def equivalent(sizes, health, aversion):
    """Two-group control. At unit aversion use the population root of the product."""
    require(type(aversion) is int and aversion in (0, 1, 2), "unsupported aversion")
    with localcontext() as ctx:
        ctx.prec = 50
        pairs = tuple(zip(sizes, health, strict=True))
        require(len(pairs) == 2 and min(sizes) > 0 and min(health) > 0, "no positive health support")
        if health[0] == health[1]:
            return decimal(health[0])
        total = sum(sizes)
        if aversion == 0:
            return decimal(sum(n * F(x) for n, x in pairs) / total)
        if aversion == 1:
            return math.prod(decimal(x)**n for n, x in pairs) ** (Decimal(1) / total)
        return decimal(total / sum(n / F(x) for n, x in pairs))


def close(observed, expected):
    require(type(observed) in (int, float) and math.isfinite(observed)
            and abs(Decimal(observed) - expected) < Decimal("1e-12"), "different paired metric")


def check(response, partition, case, epsilon):
    """Only the Atkinson series is an endpoint of this exercise."""
    require(response["analysis_type"] == "dcea_atkinson_kolm"
            and response["group_labels"] == list(PARTITIONS[partition]), "wrong group identity")
    close(response["atkinson_epsilon"], Decimal(epsilon))
    close(response["kolm_alpha"], Decimal("0.1"))
    for w, n in zip(response["group_weights"], case.sizes, strict=True):
        close(w, decimal(F(n, sum(case.sizes))))
    pairs = []
    for arm, values in (("baseline", case.base), ("intervention", case.after)):
        mean = equivalent(case.sizes, values, 0)
        ede = equivalent(case.sizes, values, epsilon)
        close(response[arm]["mean_health"], mean)
        close(response[arm]["atkinson_edeh"], ede)
        close(response[arm]["atkinson_inequality_index"], 1 - ede / mean)
        pairs.append(ede)
    change = pairs[1] - pairs[0]
    mean_change = decimal(sum(case.net) / sum(case.sizes))
    close(response["delta_mean_health"], mean_change)
    close(response["delta_atkinson_edeh"], change)
    close(response["delta_atkinson_equity"], change - mean_change)
    # The worker sends both arm summaries as binary64. These three
    # subtractions must agree exactly, even when the welfare formulas
    # round differently from the independent decimal calculation.
    first, second = response["baseline"], response["intervention"]
    mean = second["mean_health"] - first["mean_health"]
    ede = second["atkinson_edeh"] - first["atkinson_edeh"]
    require(response["delta_mean_health"] == mean and response["delta_atkinson_edeh"] == ede
            and response["delta_atkinson_equity"] == ede - mean, "inconsistent paired changes")
    return change


def request():
    source = dict(id="study07-example", version="1", evidence="synthetic",
                  access="public", validation="unvalidated")
    day = "2026-01-01"
    payload = dict(run_id="study07-resources", knowledge_cutoff=day, usage=[], quotes=[],
                   policy=dict(id="study07-scenario", version="1", currency="AUD", price_year=2026,
                               basis="economic_cost", perspective="health_focused_full_project",
                               rounding=dict(scale=2, mode="half_even")))
    for label, target, unit, count, rate in (("health", "clinic", "hour", 40, 500),
                                             ("project", "installation", "kit", 1, 25000)):
        fields = dict(target=target, unit=unit, source=source, kind="resource_use")
        quote = target + "-test-rate"
        payload["quotes"].append(dict(**fields, id=quote, amount=str(rate), per_quantity="1",
                                      currency="AUD", price_year=2026, basis="economic_cost",
                                      valid_from=day, valid_to="2027-01-01", known_from=day, components=[target]))
        payload["usage"].append(dict(**fields, id=target, use_id=target, service_date=day,
                                     quantity=str(count), quote_id=quote, attribution_object_id=label))
    return payload


def costs():
    report = ledger.evaluate_conserving_ledger(request())
    obj = report["object_views"]
    require(report["execution_mode"] == "native_dapane_verified" and report["conservation"]["conserved"]
            and set(obj) == {"health", "project"} and F(report["totals"]["exact"]) == 45000,
            "different resource ledger")
    amounts = [F(obj[k]["exact"]) for k in ("health", "project")]
    require(amounts == [20000, 25000], "wrong resource split")
    transfers = {}
    for payer, cash in (("commonwealth", 8000), ("state", 12000)):
        pv = ledger.discount_cash_flows([str(cash)], real_rate="0", timing="start_of_year")
        require(F(pv["present_value_exact"]) == cash, "different payer transfer")
        transfers[payer] = cash
    return Cost(*map(int, amounts)), transfers, report["valuation_execution"]


def preference(changes):
    require(type(changes) in (list, tuple) and len(changes) == 3
            and all(type(x) is Decimal and x.is_finite() for x in changes), "incomplete aversion grid")
    # A tie against zero cannot establish a strict reversal.
    direction = [0 if abs(v) <= Decimal("1e-12") else (1 if v > 0 else -1) for v in changes]
    return dict(direction=direction, reversals=[i for i, d in enumerate(direction) if d * direction[0] < 0],
                paired_change=[float(v) for v in changes])


def queries(cases_by_draw):
    return [dict(baseline_health=list(map(float, c.base)), intervention_health=list(map(float, c.after)),
                 group_weights=list(c.sizes), group_labels=list(PARTITIONS[partition]),
                 atkinson_epsilon=float(epsilon), kolm_alpha=0.1)
            for (partition, _, _), c in cases_by_draw.items() for epsilon in range(3)]


def paired(frame, grid, answer):
    replies = provider.verified_grid(grid, answer)
    return {key: [check(replies[3*i+eps], key[0], case, eps) for eps in range(3)]
            for i, (key, case) in enumerate(frame.items())}


def summarize(frame, changes):
    summaries = []
    for partition, scheme in product(PARTITIONS, SCHEMES):
        draws = []
        block = []
        for draw in range(4):
            key = partition, scheme, draw
            record = frame[key]
            require(record.value.denominator == 1, "unexpected cents")
            lost = [label for label, value in zip(PARTITIONS[partition], record.net, strict=True) if value < 0]
            draws.append(dict(draw_id=draw, monetary_value=int(record.value), lost_health=lost,
                              net_units=list(map(str, record.net)), **preference(changes[key])))
            block.append(changes[key])
        means = [sum(arm) / len(block) for arm in zip(*block, strict=True)]
        money = F(sum(r["monetary_value"] for r in draws), len(draws))
        require(money == -3750, "different monetary ledger")
        summaries.append(dict(partition=partition, displacement=scheme, draws=draws,
                              mean_monetary_value=int(money), **preference(means)))
    return summaries


def changed_results(frame, grid, answer):
    refused = 0
    rows = answer["grid"]

    def reject(changed):
        nonlocal refused
        try:
            paired(frame, grid, {"grid": changed})
        except (ValueError, TypeError, KeyError):
            refused += 1
            return
        raise AssertionError("accepted altered group or paired result")

    for i, old in enumerate(rows):
        def replace(row):
            reject(rows[:i] + [row] + rows[i+1:])

        for field in ("method", "input_sha256", "runtime"):
            replace(old | {field: "mismatch"})
        replace(old | {"result": rows[(i+1) % len(rows)]["result"]})
        # Keep both labels and the request identity. Exchange draws 0
        # and 1 with equal totals at positive inequality aversion.
        if i % 3 and i % 12 < 6:
            other = i + 3 if i % 12 < 3 else i - 3
            require(grid[i] != grid[other], "expected unequal allocations")
            replace(old | {"result": rows[other]["result"]})
        for attr in ("delta_atkinson_edeh", "delta_mean_health", "delta_atkinson_equity"):
            row = deepcopy(old)
            row["result"][attr] = math.nextafter(row["result"][attr], math.inf)
            replace(row)
        for attr in ("atkinson_epsilon", "kolm_alpha", "delta_atkinson_edeh", "delta_mean_health",
                     "delta_atkinson_equity", "group_weights", "group_labels", "analysis_type"):
            row = deepcopy(old)
            value = row["result"][attr]
            row["result"][attr] = value[:1] if type(value) in (str, list) else value + .0002
            replace(row)
        for arm, attr in product(("baseline", "intervention"),
                                 ("mean_health", "atkinson_edeh", "atkinson_inequality_index")):
            row = deepcopy(old)
            row["result"][arm][attr] += .0002
            replace(row)
        reject(rows[:i] + rows[i+1:])
        reject(rows + [old])
    require(refused == 1120, "incomplete response checks")
    return refused


def replay(evaluate):
    # Apply all disclosure and support conditions before starting the ledger.
    frozen = cases(CELLS, Cost(20000, 25000))
    require(frozen is not None, "held synthetic frame")
    resources, transfers, execution = costs()
    frame = cases(CELLS, resources)
    require(frame == frozen, "unexpected health displacement")
    grid = queries(frame)
    answer = evaluate("dcea_grid", {"grid": grid})
    values = paired(frame, grid, answer)
    return dict(grid_size=len(grid), grid_sha256=provider.digest(grid), response_sha256=provider.digest(answer),
                resources=resources._asdict(), transfers=transfers, valuation=execution,
                comparisons=summarize(frame, values), changed_results_refused=changed_results(frame, grid, answer))


def verify():
    require(sys.version_info[:3] == (3, 15, 1) and sys.flags.isolated, "use isolated Python 3.15.1")
    root = Path(os.environ["DHE_VOIAGE_ROOT"])
    require(root.is_absolute(), "absolute Voiage checkout required")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    bindings = {}
    for name in ("tests/verify_track23_distribution.py", "tests/test_track23_distribution.py",
                 "frontier/dapane_adapter.py", "frontier/dapane_exchange.py", "frontier/dapane-exchange.schema.json",
                 ".github/workflows/track20-dapane-discount-receiving.yml", "tests/interop/record_parity.sh",
                 "frontier/provider_ipc.py", "frontier/voiage_provider.py", "frontier/voiage-exchange.schema.json",
                 "conductor/tracks/track_25_research_execution_and_manuscripts_20261223/portfolio/study-07.md"):
        source = subprocess.check_output(["git", "show", head+":"+name], cwd=ROOT)
        require((ROOT/name).read_bytes() == source, "uncommitted source")
        bindings[name] = sha256(source).hexdigest()
    evaluate = provider.evaluator(root)
    with localcontext(Context(prec=50)):
        first = replay(evaluate)
        require(first == replay(evaluate), "changed repeated comparison")
    require(first["grid_sha256"] == "9bf2e390d1fdaa448a2dbd25f45f321c8d5646c0abd9022900ec78f4d1c01b1a"
            and [s["reversals"] for s in first["comparisons"]] == [[2], [], [], []],
            "unexpected welfare comparison")
    return dict(status="passed", slice_id="TRACK-23-PR-3", country="AU", synthetic=True, replays=2,
                epistemic_class="modelled_scenario", public_promotion_hold=True, care_approval=False,
                empirical_design_accepted=False, economic_model_accepted=False, publication_authorised=False,
                empirical_admission=False, causal_effect=None,
                track_11_causal_status="not_estimable", track_11_economic_status="not_estimable",
                qaly_gain=None, icer=None, emails_sent=0, valuation="invented_AUD_2026_at_start",
                test_value=VALUE, test_displacement_cost=DISPLACEMENT, aversion=[0, 1, 2],
                provider_revision=ledger.DAPANE_PINNED_REVISION,
                provider_binary_sha256=ledger.provider_identity(None, None)[1], voiage_revision=provider.PIN,
                source_sha256=bindings, consumer_revision=head, result=first)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--offline", required=True, action="store_true")
    parser.parse_args()
    result = verify()
    data = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    series = [item["paired_change"] for row in result["result"]["comparisons"]
              for item in (*row["draws"], row)]
    print("Study 07 differences", json.dumps(series, separators=(",", ":")), file=sys.stderr)
    valuation = result["result"]["valuation"]
    print("Study 07 resource hashes", valuation["input_digest"], valuation["output_digest"], file=sys.stderr)
    print("Checked paired health", sha256(data).hexdigest(), result["result"]["grid_sha256"],
          result["result"]["response_sha256"], result["provider_binary_sha256"],
          result["result"]["grid_size"], result["result"]["changed_results_refused"], file=sys.stderr)
    sys.stdout.buffer.write(data)

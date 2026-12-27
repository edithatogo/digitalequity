# SPDX-License-Identifier: Apache-2.0
"""Compare household and person constraints on held synthetic two-person households."""
import argparse
from itertools import product
import json
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve()
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(HERE.parent)]
import verify_track20_cohort as cohort
from verify_track20_cohort import check, digest, encode, stamp
from interop import households as wire

CASES = tuple(product(range(4), range(5)))
EXTRA = ("pooled", "unsupported", "short")
CONTROL = "8e15e124f231b1df4abdf5ccf3a1f310095a7e12571d8c1fb0fc17edff9ce180"


def arguments(a, b, reverse, mode):
    check(type(a) is int and type(b) is int and (a, b) in CASES
          and type(reverse) is bool and mode in ("area", *EXTRA), "unknown household targets")
    rows, margins, people = [], [], {}
    for area, count, children in (("A", 3, a), ("B", 4, b)):
        prefix = "" if mode == "pooled" else area + "-"
        margins.append(dict(keys=[area], target=float(count)))
        for age, n in (("adult", 2*count-children), ("child", children)):
            people[prefix+age] = people.get(prefix+age, 0.) + n
        for child in (0, 1):
            rows.append(dict(household_id=area+str(child), attributes={"area": area},
                             person_counts={prefix+"adult": 2-child, prefix+"child": child}))
    if mode == "unsupported":
        people["other"] = 1.
    if reverse:
        rows.reverse()
    spec = dict(schema_version=1, max_iterations=1 if mode == "short" else 128,
                tolerance=1e-10, seed=cohort.SEED, total_population_target=None,
                protected_strata_present=True, care_receipt=None, privacy_budget=None)
    return rows, [dict(dimensions=["area"], targets=margins)], people, spec


def solutions(a, b, mode="area"):
    """Enumerate type counts under fixed area totals, without fitting any weights."""
    rows, _, targets, _ = arguments(a, b, False, mode)
    result = []
    for x, y in CASES:
        counts = (x, 3-x, y, 4-y)
        if all(sum(n * row["person_counts"].get(k, 0) for n, row in zip(counts, rows, strict=True)) == value
               for k, value in targets.items()):
            result.append(counts)
    return result


def rust_digest(value):
    # Match struct field order in the pinned releases. The maps in
    # arguments() already have lexicographically sorted keys.
    return digest(json.dumps(value, allow_nan=False, separators=(",", ":")).encode())


def fit(engine, trace, args):
    return wire.call(cohort.PINS, trace, engine, "synthesize_ipu_json", *args)


def valid_number(n):
    return type(n) in (int, float) and math.isfinite(n) and n >= 0


def validate(args, fit):
    rows, (margin,), targets, spec = args
    check(type(fit) is dict and set(fit) == {"receipt", "weights"}, "invalid fit")
    weights, receipt = fit["weights"], fit["receipt"]
    check(type(weights) is list and len(weights) == len(rows)
          and all(type(w) is float and valid_number(w) for w in weights), "invalid household weights")
    check(type(receipt) is dict and type(receipt["iterations"]) is int
          and 1 <= receipt["iterations"] <= spec["max_iterations"], "invalid iteration count")
    # Recompute both sets of errors, including every zero target.
    cells = list(zip(rows, weights, strict=True))
    errors, totals = [], []
    for item in margin["targets"]:
        area, = item["keys"]
        observed = math.fsum(w for row, w in cells if row["attributes"]["area"] == area)
        errors.append(observed - item["target"])
        totals.append(item["target"])
    for key, target in targets.items():
        observed = math.fsum(w * row["person_counts"].get(key, 0) for row, w in cells)
        errors.append(observed - target)
        totals.append(target)
    worst = max(map(abs, errors))
    srmse = math.sqrt(math.fsum(e*e for e in errors) * len(errors)) / math.fsum(totals)
    ok = worst <= spec["tolerance"]
    for field, truth in (("max_marginal_residual", worst), ("srmse", srmse),
                         ("total_weight", math.fsum(weights))):
        value = receipt[field]
        check(valid_number(value) and abs(value - truth) < 1e-13, "inaccurate fit diagnostic")
    expected = dict(**cohort.TAGS, converged=ok, public_promotion_hold=True, privacy_budget=None,
                    iterations=receipt["iterations"], max_marginal_residual=receipt["max_marginal_residual"],
                    srmse=receipt["srmse"], total_weight=receipt["total_weight"],
                    input_sha256=rust_digest(args), output_sha256=stamp(weights))
    check(encode(receipt) == encode(expected), "unexpected hold, fit status or identity")
    check(ok or receipt["iterations"] == spec["max_iterations"], "early nonconvergence")
    return ok


def choose(args, result, candidates):
    if not validate(args, result) or len(candidates) != 1:
        return None
    counts, = candidates
    # The independent enumeration supplies the whole counts. Never
    # round, sample or silently repair a provider weight.
    for row, weight in zip(args[0], result["weights"], strict=True):
        key = ("A0", "A1", "B0", "B1").index(row["household_id"])
        check(abs(weight - counts[key]) < 1e-9, "different household solution")
    return counts


def strata(counts):
    """Encode only the seven independently identified two-member roles, preserving order."""
    check(type(counts) is tuple and len(counts) == 4 and all(type(n) is int and n >= 0 for n in counts)
          and sum(counts[:2]) == 3 and sum(counts[2:]) == 4, "unsupported household layout")
    result = []
    for area, (pairs, mixed) in zip("AB", (counts[:2], counts[2:]), strict=True):
        blocks = ([("adult", 2*pairs)] if pairs else []) + [("adult", 1), ("child", 1)]*mixed
        for i, (role, n) in enumerate(blocks):
            result.append(dict(stratum_id=f"{area}-{i}", area_id=area, age_group=role, count=n))
    return result


def reference(counts, parent):
    """Expand in household order independently of the compressed input."""
    agents = []
    for i, (area, size) in enumerate((("A", 3), ("B", 4))):
        adults = counts[i*2]
        for home in range(size):
            location = f"{area}:{home}"
            for age in ("adult", "adult" if home < adults else "child"):
                agents.append(dict(agent_id=len(agents), area_id=area, age_group=age,
                                   household_id="hh:"+location, school_id=None, workplace_id=None,
                                   shared_space_id=None, address_id="addr:"+location))
    manifest = dict(**cohort.TAGS, upstream_cohort_sha256=parent, seed=cohort.SEED,
                    agent_count=14, household_count=7, public_promotion_hold=True,
                    assigned_layers=["base_pop", "household", "school", "work", "shared_space", "address"],
                    output_sha256=rust_digest(agents))
    return dict(manifest=manifest, agents=agents)


def population(data, counts, parent):
    check(encode(data) == encode(reference(counts, parent)), "changed household members or population")
    return data["manifest"]["output_sha256"]


def compare(engine, simulator, trace, a, b, reverse, mode):
    args = arguments(a, b, reverse, mode)
    result = fit(engine, trace, args)
    candidates = solutions(a, b, mode)
    counts = choose(args, result, candidates)
    fit_ok = result["receipt"]["converged"]
    # The fixed iteration budget can miss a feasible solution at a boundary.
    expected = mode in ("area", "pooled") and a < 3 and b < 4
    check(fit_ok == expected and len(candidates) == {"pooled": 4, "unsupported": 0}.get(mode, 1),
          "unexpected feasibility or convergence")
    if counts is None:
        return None
    # This is a derived test input, not a provider-created person data file.
    rows = strata(counts)
    parent = stamp(dict(assignment="two_member_v1", order=rows, fit_sha256=stamp(result),
                        whole_counts=counts, public_promotion_hold=True))
    frame = dict(upstream_cohort_sha256=parent, strata=rows, public_promotion_hold=True)
    data = wire.call(cohort.PINS, trace, simulator, "build_agent_population_json", frame, [], 2, cohort.SEED)
    return population(data, counts, parent)


def replay(engine, simulator):
    trace, summary = [], []
    for a, b in CASES:
        direct, reverse = (compare(engine, simulator, trace, a, b, order, "area") for order in (False, True))
        check(direct == reverse, "solution changed under household reversal")
        summary.append([a, b, solutions(a, b)[0], direct])
    for mode, reverse in product(EXTRA, (False, True)):
        check(compare(engine, simulator, trace, 1, 2, reverse, mode) is None, "unverified handoff")
    methods = [item[0] for item in trace]
    check(len(methods) == 70 and methods.count("synthesize_ipu_json") == 46
          and methods.count("build_agent_population_json") == 24, "unexpected calls")
    check(stamp(summary) == CONTROL, "different households or composition")
    return dict(control_sha256=CONTROL, messages_sha256=stamp(trace),
                fits=46, boundary_stops=16, other_stops=6, populations=24,
                households_per_population=7, people_per_population=14,
                diaries=0, scheduled_events=0)


def receipt(result):
    import pyarrow

    check(pyarrow.__version__ == "27.0.0", "unexpected Arrow version")
    sources = [HERE, HERE.with_name("test_track20_people.py"), cohort.HERE,
               Path(wire.__file__), wire.SCHEMA, ROOT / "frontier/provider_ipc.py",
               HERE.parent / "interop/record_parity.sh",
               ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"]
    bindings = {}
    for p in sources:
        key = p.relative_to(ROOT).as_posix()
        data = p.read_bytes()
        check(data == subprocess.check_output(["git", "show", "HEAD:" + key], cwd=ROOT),
              "household person comparison requires committed inputs")
        bindings[key] = digest(data)
    return dict(status="passed", slice_id="TRACK-20-PR-3", scope="synthetic_two_member_ipu",
                consumer_revision=cohort.revision(ROOT), consumer_python="3.15.1",
                providers={name: dict(revision=revision, lock_sha256=lock)
                           for name, (revision, lock) in cohort.PINS.items()},
                source_sha256=bindings, rustc="1.100.1", pyarrow=pyarrow.__version__,
                protocol=wire.VERSION, replays=2, seed=cohort.SEED, synthetic=True,
                public_promotion_hold=True, empirical_admission=False, care_approval=False,
                publication_authorised=False, epistemic_class="modelled_scenario",
                **result)


def verify(root):
    check(sys.version_info[:3] == (3, 15, 1) and sys.flags.isolated,
          "requires isolated Python 3.15.1")
    with TemporaryDirectory() as temp:
        engine = cohort.build("populate", root, Path(temp) / "populate")
        simulator = cohort.build("Syspop", root, Path(temp) / "Syspop")
        first = replay(engine, simulator)
        check(first == replay(engine, simulator), "changed household replay")
    for name, pin in cohort.PINS.items():
        cohort.check_tree(root / name, pin)
    return receipt(first)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider-root", type=Path, required=True)
    parser.add_argument("--offline", action="store_true", required=True)
    args = parser.parse_args()
    result = verify(args.provider_root.resolve())
    body = (json.dumps(result, allow_nan=False, sort_keys=True, indent=2) + "\n").encode()
    print("Checked household people", digest(body), result["control_sha256"], result["messages_sha256"],
          result["fits"], result["populations"], result["boundary_stops"], result["other_stops"],
          file=sys.stderr)
    sys.stdout.buffer.write(body)

# SPDX-License-Identifier: Apache-2.0
"""Check the protected software path with fixed, public seeds on invented margins."""
import argparse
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
from verify_track20_people import rust_digest
from interop import households as wire

COUNTS = (0., 0., 1., 1., 4., 8., 16., 32.)
CASES = ((0.5, 1.), (1., 1.), (2., 1.), (1., 2.))
SEEDS = range(16)
CATEGORIES = tuple("abcdefgh")
REFERENCE = 128.


def budget(epsilon):
    check(type(epsilon) is float and epsilon in (0.5, 1., 2.), "unknown test budget")
    return dict(epsilon=epsilon, delta=0., mechanism="laplace")


def margin(values):
    cells = [dict(keys=[name], target=x) for name, x in zip(CATEGORIES, values, strict=True)]
    return [dict(dimensions=["cell"], targets=cells)]


def finite_vector(values):
    return (type(values) is list and len(values) == len(COUNTS)
            and all(type(v) is float and math.isfinite(v) for v in values))


def perturb(engine, calls, seed, epsilon, sensitivity, *, reference=False):
    check(type(seed) is int and seed in SEEDS and type(sensitivity) is float
          and (epsilon, sensitivity) in CASES, "unregistered scale or seed")
    values = [REFERENCE]*len(COUNTS) if reference else COUNTS
    result = wire.call(cohort.PINS, calls, engine, "perturb_marginals_laplace_json",
                       margin(values), sensitivity, budget(epsilon), seed)
    group, = result
    cells = group.get("targets")
    check(type(cells) is list and len(cells) == len(COUNTS)
          and all(type(item) is dict for item in cells), "incomplete noise response")
    targets = [item.get("target") for item in cells]
    check(finite_vector(targets) and min(targets) >= 0 and encode(result) == encode(margin(targets)),
          "wrong targets or labels")
    return targets


def align(shifts, targets, epsilon, sensitivity):
    """Check scale and nonnegative clipping before any coarsening."""
    check(finite_vector(shifts) and finite_vector(targets) and min(targets) >= 0
          and type(sensitivity) is float and type(epsilon) is float and (epsilon, sensitivity) in CASES,
          "invalid noise comparison")
    fixed = []
    for start, change, actual in zip(COUNTS, shifts, targets, strict=True):
        expected = max(0., start + change*sensitivity/epsilon)
        check(abs(actual-expected) < 1e-12 and (actual == 0.) == (expected == 0.),
              "wrong noise scale or clipping")
        # Resolve the next fit on exact binary inputs. A close call on
        # either side of a rounding boundary must yield the same count.
        n = round(actual*16)
        check(n == round(expected*16), "ambiguous test weight")
        fixed.append(n/16)
    return fixed


def config(seed, epsilon):
    return dict(schema_version=1, max_iterations=1, tolerance=1e-10, seed=seed,
                total_population_target=None, protected_strata_present=True,
                care_receipt=None, privacy_budget=budget(epsilon))


def check_fit(result, weights, metadata, identity):
    receipt = dict(**cohort.TAGS, converged=True, iterations=1, max_marginal_residual=0.,
                   srmse=0., total_weight=sum(weights), input_sha256=identity, output_sha256=stamp(weights),
                   public_promotion_hold=True, privacy_budget=metadata)
    check(encode(result) == encode(dict(weights=weights, receipt=receipt)), "changed protected fit")


def fit(engine, calls, weights, seed, epsilon):
    spec = config(seed, epsilon)
    rows = [dict(cell=name) for name in CATEGORIES]
    cols = dict(n_rows=len(rows), columns=dict(cell=list(range(len(rows)))),
                cardinalities=dict(cell=len(rows)))
    cases = [("synthesize_ipf_json", rows, margin(weights)),
             ("synthesize_ipf_columnar_json", cols, [dict(dimension="cell", targets=weights)])]
    for method, data, margins in cases:
        args = data, margins, spec
        result = wire.call(cohort.PINS, calls, engine, method, *args)
        check_fit(result, weights, spec["privacy_budget"], rust_digest(args))


def one_seed(engine, calls, seed):
    anchor = perturb(engine, calls, seed, 1., 1., reference=True)
    check(min(anchor) > 0., "clipping on the positive test control")
    shifts = [x-REFERENCE for x in anchor]
    changes, clipped = [], 0
    for epsilon, sensitivity in CASES:
        targets = perturb(engine, calls, seed, epsilon, sensitivity)
        weights = align(shifts, targets, epsilon, sensitivity)
        clipped += sum(value == 0. for value in targets)
        fit(engine, calls, weights, seed, epsilon)
        changes.append(weights)
    check(changes[0] == changes[-1], "equal noise scales disagree")
    return stamp(changes), clipped


def replay(engine):
    calls, by_seed = [], []
    for seed in SEEDS:
        by_seed.append(one_seed(engine, calls, seed))
    panels, clipped = zip(*by_seed, strict=True)
    check(len(set(panels)) == len(SEEDS) and 0 < sum(clipped) < 512, "missing seed or clipping contrast")
    methods = [m for m, _, _ in calls]
    check(len(calls) == 208 and methods.count("perturb_marginals_laplace_json") == 80
          and methods.count("synthesize_ipf_json") == methods.count("synthesize_ipf_columnar_json") == 64,
          "unexpected provider path")
    return dict(messages_sha256=stamp(calls), comparison_sha256=stamp(by_seed),
                raw_zero_targets=sum(clipped), targets_compared=512, seeds=len(SEEDS),
                perturbations=80, row_fits=64, column_fits=64, public_promotion_hold=True,
                privacy_guarantee_claimed=False, population_created=False)


def verify(root):
    import pyarrow

    check(sys.version_info[:3] == (3, 15, 1) and sys.flags.isolated
          and pyarrow.__version__ == "27.0.0", "requires isolated Python 3.15.1 and locked Arrow")
    with TemporaryDirectory() as tmp:
        engine = cohort.build("populate", root, Path(tmp))
        first = replay(engine)
        check(first == replay(engine), "changed perturbation replay")
    revision, lock = cohort.PINS["populate"]
    cohort.check_tree(root / "populate", cohort.PINS["populate"])
    sources = [HERE, HERE.with_name("test_track20_perturbation.py"), cohort.HERE,
               HERE.with_name("verify_track20_people.py"), Path(wire.__file__), wire.SCHEMA,
               ROOT / "frontier/provider_ipc.py", HERE.parent / "interop/record_parity.sh",
               ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"]
    hashes = {}
    for path in sources:
        key = path.relative_to(ROOT).as_posix()
        data = path.read_bytes()
        check(data == subprocess.check_output(["git", "show", "HEAD:" + key], cwd=ROOT),
              "uncommitted comparison source")
        hashes[key] = digest(data)
    return dict(status="passed", slice_id="TRACK-20-PR-3", scope="synthetic_perturbation",
                consumer_revision=cohort.revision(ROOT), consumer_python="3.15.1",
                source_sha256=hashes, rustc="1.100.1", pyarrow=pyarrow.__version__,
                protocol=wire.VERSION, populate=revision, populate_lock=lock,
                replays=2, synthetic=True, publication_authorised=False,
                care_approval=False, empirical_admission=False, epistemic_class="modelled_scenario",
                **first)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider-root", type=Path, required=True)
    parser.add_argument("--offline", action="store_true", required=True)
    args = parser.parse_args()
    result = verify(args.provider_root.resolve())
    body = (json.dumps(result, allow_nan=False, sort_keys=True, indent=2) + "\n").encode()
    print("Checked protected margins", digest(body), result["messages_sha256"], result["comparison_sha256"],
          result["raw_zero_targets"], result["perturbations"], result["row_fits"], result["column_fits"],
          file=sys.stderr)
    sys.stdout.buffer.write(body)

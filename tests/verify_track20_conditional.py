# SPDX-License-Identifier: Apache-2.0
"""Check every conditional decision and preserve gaps on a fixed finite grid."""
import argparse
from functools import cache
from itertools import product
import json
from math import erfc, isfinite, sqrt
import os
from pathlib import Path
from statistics import NormalDist
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve()
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from frontier import quasi_experimental_frontier as local
from tests.interop import conditional_worker as wire
from tests.interop.conditional_worker import check, digest, encode

SCHEMA = HERE.parent / "interop/conditional.schema.json"
WORKER = Path(wire.__file__).resolve()
LOCK = WORKER.with_name("moderndid.lock")
LOCK_HASH = "1240b102b6718c504c5f00ae6b2fcf50a836b3b473f0e0701f75ff5d3cce1813"
ANSWERS = "fbc151b8811aadf408425871b4635f49e69497a09ef907d65452e181d5a6210a"
BOTH = "7dff6f804857435fbf22233befc58628540af2ee1df7f888fc3c0da380ed0357"
TICKS = range(-80, 81)
HOLDS = dict(track_11_causal_status="not_estimable", track_11_economic_status="not_estimable",
             empirical_design_accepted=False, economic_model_accepted=False, causal_effect=None,
             qaly_gain=None, icer=None, emails_sent=0)


def design():
    cases = []
    # Coefficients and M in eighths. Correlation in quarters.
    for curve, centre, rho, m in product((None, 0, 2, -2, 6, -6, 8, -8), (-4, 0, 4), (-1, 0, 1), (0, 1, 2)):
        last = centre // 2
        n, first = (1, 0) if curve is None else (2, curve + 2 * last)
        cases.append((len(cases), n, first, last, centre - last, rho, m))
    # A missed set and a truncated set in both directions.
    for centre in (-32, 32, -20, 20):
        cases.append((len(cases), 1, 0, 0, centre, 0, 0))
    return cases


def tail_ratio(case, tick):
    """Conditional tail probability of the largest signed, standardised excess."""
    _, n, first, last, post, rho, m = case
    r = rho / 4
    # Dropping the omitted zero leaves the historical second difference
    # and the one at the intervention. Scale cancels in standardisation.
    final = last + post - tick / 4
    changes = [(final, sqrt(2 + 2*r))]
    if n == 2:
        changes.insert(0, (first - 2*last, sqrt(5 - 4*r)))
    moments = [((sign * x - m) / se, i, sign)
               for sign in (1, -1) for i, (x, se) in enumerate(changes)]
    score, which, direction = max(moments, key=lambda v: v[0])
    if score <= 0:
        return 1.
    lower = -float("inf")
    for other, j, sign in moments:
        if which == j and direction == sign:
            continue
        corr = -1.
        if which != j:
            corr = direction * sign * (r*r - r - 2) / (changes[0][1] * changes[1][1])
        # At selected score u, the other excess becomes other+corr*(u-score).
        # Solve u >= other+corr*(u-score) for each competitor.
        lower = max(lower, (other - corr * score) / (1 - corr))
    check(isfinite(lower) and lower <= score + 1e-12, "empty selection event")
    tail = erfc(score / sqrt(2))
    base = erfc(min(score, lower) / sqrt(2))
    check(0 < tail <= base, "numerical tail outside the qualified range")
    return tail / base


def local_interval(case):
    _, n, first, last, post, _, limit = case
    pre, m = [first / 8, last / 8][-n:], limit / 8
    result = local.compute_honest_did_bounds(
        pre, post / 8, .125, se_pre=.125, m_grid=[m], method="smoothness", post_horizon=1)
    centre = (last + post) / 8
    width = m + NormalDist().inv_cdf(.975) / 4
    expected = dict(method="smoothness", inference_mode="conservative_cauchy_schwarz_union_bound",
                    adjusted_point_estimate=centre, se_effective=.25, se_pre_used=.125,
                    se_post=.125, post_horizon=1, alpha=.05, epistemic_class="partial_id_bound", **HOLDS)
    check(encode({k: result[k] for k in expected}) == encode(expected), "local assumptions changed")
    row, = result["grid"]
    compatible = n == 1 or abs(first - 2*last) <= limit
    plugin = dict(m=m, pre_trend_compatible_plug_in=compatible,
                  identified_set_lb=centre-m if compatible else None,
                  identified_set_ub=centre+m if compatible else None,
                  excludes_zero_id_set=(abs(centre) > m) if compatible else None,
                  excludes_zero_ci=abs(centre) > width)
    check(encode({k: row[k] for k in plugin}) == encode(plugin)
          and encode(row) == encode(result["max_m_summary"]), "local decisions changed")
    left, right = row["ci_lb"], row["ci_ub"]
    check(type(left) is type(right) is float and abs(left - (centre-width)) < 1e-12
          and abs(right - (centre+width)) < 1e-12, "local uncertainty changed")
    return left, right


def components(mask):
    check(len(mask) == len(TICKS) and all(type(flag) is bool for flag in mask), "invalid acceptance mask")
    spans = []
    for i, flag in enumerate(mask):
        if flag:
            if i == 0 or not mask[i-1]:
                spans.append([TICKS[i], TICKS[i]])
            spans[-1][1] = TICKS[i]
    return spans


def compare(replies):
    check(len(replies) == 35420, "incomplete conditional response")
    both, accepted, spans = [], [], []
    gaps = hidden = missed = clipped = conditional_only = local_only = 0
    width = len(TICKS)
    for case in design():
        index = case[0]
        left, right = local_interval(case)
        mask = []
        for k, row in zip(TICKS, replies[width*index:width*(index+1)], strict=True):
            p = tail_ratio(case, k)
            check(abs(p - .05) > 1e-4, "ambiguous conditional boundary")
            take = p >= .05
            check(encode(row) == encode((index, k, take)), "conditional decision differs")
            mask.append(take)
            conservative = left <= k / 32 <= right
            if k == 0:
                conditional_only += take and not conservative
                local_only += conservative and not take
            accepted.append((index, k, int(take)))
            both.append((index, k, int(take), int(conservative)))
        parts = components(mask)
        spans.append(parts)
        gaps += len(parts) > 1
        missed += not parts
        clipped += mask[0] or mask[-1]
        if parts and parts[0][0] < 0 < parts[-1][1] and not mask[80]:
            hidden += 1
    summary = dict(cases=len(spans), points=len(accepted), conditional=sum(row[2] for row in both),
                   conservative=sum(row[3] for row in both), different=sum(a != b for _, _, a, b in both),
                   disconnected=gaps, hull_hides_zero_exclusion=hidden, empty_grid=missed, edge=clipped,
                   zero_conditional_only=conditional_only, zero_conservative_only=local_only)
    check(summary == dict(cases=220, points=35420, conditional=6180, conservative=8456,
                          different=4208, disconnected=102, hull_hides_zero_exclusion=56,
                          empty_grid=2, edge=2, zero_conditional_only=16, zero_conservative_only=60),
          "unexpected set counts")
    rows = "".join("%d %d %d %d\n" % row for row in both).encode()
    check(digest(encode(accepted)) == ANSWERS and digest(rows) == BOTH, "changed decision grid")
    return summary, digest(encode(spans))


@cache
def validator():
    from jsonschema import Draft202012Validator
    spec = json.loads(SCHEMA.read_bytes())
    Draft202012Validator.check_schema(spec)
    return Draft202012Validator(spec)


def input_message():
    rows = design()
    raw = wire.pack(rows)
    request = wire.header(raw)
    validator().validate(request)
    prefix = encode(request)
    check(wire.read(raw, prefix) == rows, "conditional input differs")
    return raw, prefix


def receive(raw, prefix, request):
    check(prefix == encode(wire.header(raw, request)), "unregistered conditional result")
    validator().validate(json.loads(prefix))
    return compare(wire.read(raw, prefix, request))


def provider_inventory(source):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=source, text=True).strip()

    check(git("rev-parse", "HEAD") == wire.FIELDS["revision"]
          and Path(git("rev-parse", "--show-toplevel")).resolve() == source
          and not git("status", "--porcelain", "--untracked-files=all"),
          "use a clean checkout of the pinned ModernDiD release")
    files = git("ls-files", "moderndid/didhonest/*.py").splitlines()
    check(len(files) == 26 and "moderndid/didhonest/arp_no_nuisance.py" in files,
          "incomplete provider")
    modules = {f: digest((source / f).read_bytes()) for f in files}
    check(digest(encode(modules)) == "bb008073f4dd61dca892e894b4f612eb5ba6453a70d5515307acb498fca55001",
          "different provider sources")
    return modules


def sources():
    out = {}
    for f in (HERE, WORKER, SCHEMA, LOCK, Path(local.__file__).resolve(),
              HERE.with_name("test_track20_conditional.py"), ROOT / "tests/interop/record_parity.sh",
              ROOT / ".github/workflows/track20-dapane-discount-receiving.yml"):
        name = f.relative_to(ROOT).as_posix()
        raw = f.read_bytes()
        check(raw == subprocess.check_output(["git", "show", "HEAD:" + name], cwd=ROOT),
              "uncommitted comparison input")
        out[name] = digest(raw)
    return out


def run(source, python):
    check(sys.version_info[:3] == (3, 15, 1) and sys.flags.isolated, "use isolated Python 3.15.1")
    check(digest(LOCK.read_bytes()) == LOCK_HASH, "unexpected provider lock")
    modules, bound = provider_inventory(source), sources()
    raw, request = input_message()
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
               POLARS_MAX_THREADS="1", NUMEXPR_NUM_THREADS="1")
    answer = None
    for _ in range(2):
        with TemporaryDirectory() as folder:
            path = Path(folder)
            (path / "input.arrow").write_bytes(raw)
            (path / "request.json").write_bytes(request)
            code = subprocess.check_output([python, "-I", "-B", WORKER], cwd=folder,
                                           env=env, input=b"", timeout=180)
            check(code == encode(modules), "installed provider differs from the pin")
            data = (path / "output.arrow").read_bytes()
            prefix = (path / "reply.json").read_bytes()
            summary, span_hash = receive(data, prefix, request)
            replay = (data, prefix, summary, span_hash)
            check(answer is None or answer == replay, "conditional replay changed")
            answer = replay
    check(modules == provider_inventory(source) and sources() == bound, "inputs changed")
    return dict(status="passed", slice_id="TRACK-20-PR-3", provider="moderndid==0.4.1",
                provider_python="3.14.10", consumer_python="3.15.1", pyarrow="27.0.0",
                provider_revision=wire.FIELDS["revision"], provider_files=len(modules),
                provider_modules_sha256=digest(encode(modules)), lock_sha256=LOCK_HASH,
                consumer_revision=subprocess.check_output(["git", "rev-parse", "HEAD"],
                                                          cwd=ROOT, text=True).strip(),
                source_sha256=bound, summary=summary, input_sha256=digest(request), reply_sha256=digest(prefix),
                design_sha256=wire.FIELDS["design_sha256"], component_sha256=span_hash,
                accepted_sha256=ANSWERS, comparison_sha256=BOTH, replays=2, synthetic=True,
                epistemic_class="modelled_scenario", empirical_admission=False, care_approval=False,
                public_promotion_hold=True, publication_authorised=False,
                confidence_set_equivalence=False, mirror_retired=False, **HOLDS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--provider-root", type=Path, required=True)
    parser.add_argument("--provider-python", type=Path, required=True)
    parser.add_argument("--offline", action="store_true", required=True)
    args = parser.parse_args()
    result = run(args.provider_root.resolve(), args.provider_python.absolute())
    body = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode()
    print("Checked conditional grid", digest(body), result["input_sha256"], result["reply_sha256"],
          result["provider_modules_sha256"], result["component_sha256"], ANSWERS, BOTH, file=sys.stderr)
    sys.stdout.buffer.write(body)

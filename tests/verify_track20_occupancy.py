# SPDX-License-Identifier: Apache-2.0
"""Four fixed synthetic household scenarios through the pinned Kairos scheduler."""
import argparse
from collections import Counter
import json
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve()
ROOT = HERE.parents[1]
SCHEMA = HERE.parent / "interop/occupancy.schema.json"
sys.path[:0] = [str(ROOT), str(HERE.parent)]
import verify_track20_kairos as kairos
from verify_track20_cohort import check, digest, stamp, event_schema, encode
from interop import dispatch
from frontier import kairos_populate_fnq_twin as twin

FIXTURES = {
    1: "a0ddccd477918b96338769f708931055ec3c4f2f49f5ab96d2cfa03765dae302",
    42: "92861f888b0d94a8d0be17e2595664e148d2f5a3599039833c66033aa6872331",
    20231213: "eb49e0952cbb417b7cb73d283dabf4f5557f8e41bdc9cde29a09ce8cddeaecbf",
    20241028: "d3b44f67a9441acac01371ab6fdb0db14db9e0c8924acdd94dbb3b2189eacf03",
}
LEDGERS = {
    1: "e03c43b85b34964df6d996e2d00e314e4416a37193fb3ec6880c1cc9904ea36e",
    42: "cdd5d91711e6f6eb2f4f0c3a8f1623f9447233652aa523e0ffa4e6e739ab06ad",
    20231213: "c7d41787a4414640ea8c6dfb9697248057156797fb698bc7d2a4e991c4effb8d",
    20241028: "be8c7a051f62bfef88e278c5ea89c2b324571927e5979a06cb6a00d5f4282526",
}
USAGE = {3: ("power", "residential_power_outage"), 4: ("mnhp-battery", "mnhp_battery_depletion"),
         7: ("retrieval", "aeromedical_retrieval_delay"), 8: ("ed", "emergency_department_presentation")}


def accepted_cells(bundle):
    seed = bundle["seed"]
    check(type(seed) is int and seed in FIXTURES and bundle["synthetic_demonstration"] is True
          and bundle["public_promotion_hold"] is False and bundle["care_strata_count"] == 0
          and bundle["publication_authorised"] is bundle["analytical_admission"] is False
          and twin._replay_digest(bundle) == bundle["deterministic_replay_sha256"] == FIXTURES[seed],
          "expected an unheld, unmodified synthetic fixture")
    twin._check_area_export(bundle)
    return bundle["population"]["households"]


def schedule(seed, cells):
    # Independent threshold arithmetic and three priority groups. No event clocks.
    groups = [[], [], []]
    for index, cell in enumerate(cells):
        if not cell["household_count"]:
            continue

        def reached(stage, percent):
            word = digest(f"{seed}:{cell['household_id']}:{stage}".encode())[:8]
            return int(word, 16) * 100 < percent * 2**32

        power, road = reached("power", 30), reached("road", 25)
        for code, flag in [(1, reached("wind", 18)), (2, reached("flood", 12)), (3, power),
                           (5, reached("tower", 40)), (6, road)]:
            if flag:
                groups[0].append((index, code))
        if power and reached("battery", 55):
            groups[1].append((index, 4))
        if power or road:
            groups[1].append((index, 7))
            if reached("ed", 20):
                groups[2].append((index, 8))
    return [(rank, i, code) for rank, group in enumerate(groups) for i, code in group]


def expected_outputs(bundle, cells):
    seed = bundle["seed"]
    ledger = twin.build_dapane_usage_ledger(bundle)
    check(ledger["pricing_status"] == "unpriced" and ledger["quotes"] == []
          and ledger["run_id"] == bundle["run_id"]
          and ledger["replay_sha256"] == FIXTURES[seed] == twin._replay_digest(bundle)
          and ledger["epistemic_class"] == "modelled_scenario"
          and ledger["public_promotion_hold"] is ledger["publication_authorised"]
          is ledger["analytical_admission"] is False,
          "unverified ledger or unexpected valuation")
    for row in ledger["usage"]:
        amount = row["quantity"]
        check(type(amount) is str and amount.isascii() and amount.isdecimal() and not amount.startswith("0"),
              "expected a positive canonical integer quantity")
    # Bind every allocation and hold as well as the event inventory and units.
    check(stamp(ledger) == LEDGERS[seed], "changed ledger")
    entries = {row["id"]: row for row in ledger["usage"]}
    check(len(entries) == ledger["event_count"] == len(ledger["usage"]), "duplicate usage")
    totals, amounts = Counter(), Counter()
    log, usage = [], []
    for seq, (rank, index, code) in enumerate(schedule(seed, cells)):
        cell = cells[index]
        count = cell["household_count"]
        totals[twin.CASCADE_STAGES[code - 1]] += count
        reference = None
        if code in USAGE:
            prefix, resource = USAGE[code]
            reference = f"cell-{index}-stage-{code}"
            name = cell["household_id"]
            row = entries.pop(prefix + "-" + name)
            quantity, remainder = divmod(int(row["quantity"]), count)
            unit = "presentation" if code == 8 else "household_ticks"
            check(row["household_id"] == name and row["household_count"] == count and row["unit"] == unit
                  and row["usage_type"] == resource and row["sa3_code"] == cell["sa3_code"]
                  and not remainder and quantity > 0 and (code != 8 or quantity == 1), "unit mismatch")
            amounts[resource] += int(row["quantity"])
            usage.append(dict(payload_ref=reference, quantity=int(row["quantity"]), unit=unit,
                              duration=None if code == 8 else quantity))
        log.append(dict(schema_version=2, run_id=FIXTURES[seed], event_id_index=seq, event_id_gen=seq,
                        entity_id_index=index, entity_id_gen=0, time_ticks_hi=0, time_ticks_lo=0,
                        time_scale="ticks", priority=rank, sequence=seq, event_kind=f"custom:{code}",
                        status="dispatched", payload_ref=reference))
    check(not entries and dict(totals) == bundle["cascade"]["stage_counts"], "incomplete cascade")
    return log, usage, amounts


REFUSALS = 12


def refusals(binary, manifest, payload, first_id):
    def packet(**changes):
        return encode({**manifest, **changes}).encode() + b"\n" + payload

    original = first_id.encode()
    altered = payload.replace(original, b"x" + original[1:], 1)
    check(altered != payload, "missing cell identifier")
    valid = packet()
    cases = [
        ([], packet(seed=2)), ([], packet(seed=1)), ([], packet(fixture_sha256="0" * 64)),
        ([], valid[:-len(payload)] + altered), ([], valid[:-1]), ([], valid + b"x"),
        ([], packet(seed=42.0)), ([], packet(public_promotion_hold=True)),
        ([], packet(publication_authorised=True)), ([], payload),
        (["extra"], valid), ([FIXTURES[42], "42"], payload),
    ]
    check(len(cases) == REFUSALS, "occupancy refusal count")
    with TemporaryDirectory() as temp:
        output = Path(temp) / "unexpected.arrow"
        for args, data in cases:
            result = subprocess.run([binary, *args, output], input=data, capture_output=True, timeout=15)
            check(result.returncode == 1 and not result.stdout and not output.exists()
                  and result.stderr == b'Error: "unverified occupancy"\n',
                  "native helper accepted unregistered input")


def scenario(seed, binary, comparisons=None):
    import pyarrow as pa
    from jsonschema import Draft202012Validator

    bundle = twin.run_twin_pipeline(seed=seed)
    cells = accepted_cells(bundle)
    log, usage, amounts = expected_outputs(bundle, cells)
    fields = pa.schema([pa.field("household_id", pa.string(), nullable=False),
                        pa.field("household_count", pa.uint64(), nullable=False)])
    sink = pa.BufferOutputStream()
    with pa.ipc.new_stream(sink, fields) as writer:
        writer.write_table(pa.Table.from_pylist(cells, schema=fields))
    payload = sink.getvalue().to_pybytes()
    manifest = dict(schema_version=1, source="dhe.synthetic_household_cells.v1", medallion_layer="gold",
                    epistemic_class="modelled_scenario", seed=seed, fixture_sha256=FIXTURES[seed],
                    households=sum(r["household_count"] for r in cells), cells=len(cells),
                    active=sum(r["household_count"] > 0 for r in cells), input_sha256=digest(payload),
                    provider_revision=bundle["kairo_ecs_pinned_revision"], log_schema="kairo_ecs.event_log.v2",
                    usage_schema="dhe.unpriced_usage.v1", public_promotion_hold=bundle["public_promotion_hold"],
                    publication_authorised=bundle["publication_authorised"])
    schema = json.loads(SCHEMA.read_bytes())
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(manifest)
    request = stamp(manifest)
    if seed == 42:
        refusals(binary, manifest, payload, cells[0]["household_id"])
    with TemporaryDirectory() as temp:
        target = Path(temp) / "unpriced.arrow"
        message = encode(manifest).encode() + b"\n" + payload
        events = subprocess.check_output([binary, target], input=message, timeout=15)
        check(target.is_file() and not target.is_symlink() and target.stat().st_nlink == 1, "usage output")
        output = target.read_bytes()
    items = pa.schema([("payload_ref", pa.large_string()), ("quantity", pa.uint64()),
                       ("unit", pa.large_string()), ("duration", pa.uint64())])

    def checked_stream(message, layout, role, expected):
        raw, table = dispatch.unpack(message, request, role, len(expected))
        rows = table.to_pylist()
        check(table.schema.equals(layout, check_metadata=True) and rows == expected,
              "native events or unpriced usage differ")
        return raw, rows

    raw, _ = checked_stream(events, event_schema(), dispatch.EVENT, log)
    stored, verified_usage = checked_stream(output, items, dispatch.USAGE, usage)
    if comparisons is not None:
        from interop import usage_rates
        comparisons.extend(usage_rates.check_native(seed, verified_usage))
    return dict(seed=seed, manifest_sha256=stamp(manifest), log_sha256=digest(raw), usage_sha256=digest(stored),
                events=len(log), entries=len(usage), totals=dict(amounts),
                presentation_lines=sum(row["unit"] == "presentation" for row in usage))


def replay(binary, costs=None):
    comparisons = [] if costs is not None else None
    results = [scenario(seed, binary, comparisons) for seed in FIXTURES]
    if costs is not None:
        check(len(comparisons) == costs["calls_per_replay"] and
              stamp(comparisons) == costs["comparisons_sha256"], "Dapane test amounts changed")
    return dict(scenarios=len(results), events=sum(row["events"] for row in results),
                usage_entries=sum(row["entries"] for row in results),
                presentation_lines=sum(row["presentation_lines"] for row in results),
                presentations=sum(row["totals"][USAGE[8][1]] for row in results),
                household_ticks={name: sum(row["totals"][name] for row in results)
                                 for _, name in (USAGE[3], USAGE[4], USAGE[7])},
                replay_sha256=stamp(results))


def rate_receipt():
    """Require the exact installed binary on readback as well as execution."""
    import os
    from frontier import dapane_adapter as dapane
    from interop import usage_rates as rates

    root = Path(os.environ.get("DHE_DAPANE_ROOT", ""))
    expected = os.environ.get("DHE_DAPANE_BINARY_SHA256")
    check(root.is_absolute() and expected, "explicit Dapane installation required")
    binary = root / "target/debug/dapane"
    check(dapane.DAPANE_PINNED_REVISION == rates.PIN
          and binary.is_file() and not binary.is_symlink() and digest(binary.read_bytes()) == expected
          and subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip() == rates.PIN,
          "unqualified Dapane binary")
    return dict(provider_revision=rates.PIN, provider_binary_sha256=expected, calls_per_replay=16,
                assumed_cents_by_stage={k: v for k, (_, v) in rates.CENTS.items()},
                illustrated_price_year=2026, overlap_combined=False, empirical_valuation=False,
                comparisons_sha256="c981f9f6926849e77e21741c54c89b5ae8711cd7f07c062ad4e899c6b782c1d6")


def receipt(*, with_rates=False):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT)

    hashes = {}
    inputs = [*dispatch.SOURCES, HERE, SCHEMA, kairos.OCCUPANCY, kairos.HERE, HERE.parent / "verify_track20_cohort.py",
              ROOT / "frontier/kairos_populate_fnq_twin.py"]
    extra = {}
    if with_rates:
        inputs.extend([HERE.parent / "interop/usage_rates.py", ROOT / "frontier/dapane_adapter.py",
                       ROOT / "frontier/dapane_exchange.py", ROOT / "frontier/provider_ipc.py",
                       ROOT / "frontier/dapane-exchange.schema.json"])
        extra["separate_test_rates"] = rate_receipt()
    for path in inputs:
        key = str(path.relative_to(ROOT))
        data = path.read_bytes()
        check(data == git("show", "HEAD:" + key), "occupancy receipt mismatch with source")
        hashes[key] = digest(data)
    return {
        "status": "passed", "slice_id": "TRACK-20-PR-3", "scope": "invented weighted household dispatch",
        "consumer_revision": git("rev-parse", "HEAD").decode().strip(), "source_sha256": hashes,
        "consumer_python": "3.15.1", "rustc": "1.99.1", "pyarrow": "27.0.0",
        "provider_revision": twin.KAIROS_PINNED_REVISION, "lock_sha256": kairos.LOCK_SHA256,
        "scenarios": 4, "events": 1937, "usage_entries": 1024, "presentation_lines": 95,
        "presentations": 1085, "replays": 2, "native_refusals_per_replay": REFUSALS,
        "dispatch_schema": dispatch.VERSION,
        "household_ticks": {"residential_power_outage": 88595, "mnhp_battery_depletion": 29701,
                            "aeromedical_retrieval_delay": 107159},
        "replay_sha256": "6fd5200d82bc2aceec19598a57feb74dcd18de5aa9ed2fb8870ce6555afc2f84",
        "ledger_sha256": {str(seed): h for seed, h in LEDGERS.items()},
        "pricing_status": "unpriced", "empirical_status": "not_estimable", "epistemic_class": "modelled_scenario",
        "mirror_retired": False, "publication_authorised": False, "care_approval": False, **extra,
    }


def verify(root, *, with_rates=False):
    import pyarrow as pa

    check(pa.__version__ == "27.0.0", "unexpected Arrow version")
    result = receipt(with_rates=with_rates)
    costs = result.get("separate_test_rates")
    kairos.checked_provider(root)
    with TemporaryDirectory() as temp:
        runner = kairos.build(root, Path(temp), source=kairos.OCCUPANCY)
        first = replay(runner, costs)
        second = replay(runner, costs)
    if costs is not None:
        check(rate_receipt() == costs, "changed test provider")
    kairos.checked_provider(root)
    keys = ("scenarios", "events", "usage_entries", "presentation_lines",
            "presentations", "household_ticks", "replay_sha256")
    check(first == second == {k: result[k] for k in keys}, "unexpected occupancy replay")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--provider-root", type=Path)
    mode.add_argument("--check-receipt", type=Path)
    parser.add_argument("--with-test-rates", action="store_true",
                        help="separately check invented Dapane rates after native usage verification")
    args = parser.parse_args()
    check(platform.python_version() == "3.15.1", "requires Python 3.15.1")
    if args.check_receipt is not None:
        check(args.check_receipt.read_bytes() == (json.dumps(receipt(with_rates=args.with_test_rates), indent=2) + "\n").encode(),
              "occupancy receipt mismatch")
    else:
        print(json.dumps(verify(args.provider_root.resolve(), with_rates=args.with_test_rates), indent=2))

# SPDX-License-Identifier: Apache-2.0
"""Check three pinned Rust providers on invented cells, with no installation or real input."""
from __future__ import annotations

import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import importlib.util
from itertools import product
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

HERE = Path(__file__).resolve()
ROOT = HERE.parents[1]
SCHEMA = HERE.parent / "interop/cohort.schema.json"
DIARY_SCHEMA = HERE.parent / "interop/diary.schema.json"
sys.path[:0] = [str(ROOT), str(HERE.parent)]
import verify_track20_kairos as kairos
from frontier import kairos_populate_fnq_twin as twin
from interop import dispatch
from interop import households as wire
from interop import shared_cohort as files

TRACE = "b9e5d4c861e05b6a657abb1ee0fe97118917f929ac20d1a2bf04a02099f84a79"

PINS = {
    "populate": ("88024d12691a0284a912bd4aef2b55e8ba138593",
                 "7aef255e334c6f53b0654fad07bcf4e6420eef982eb7aa534d756430684824e2"),
    "Syspop": ("f6d5b84ce48a2b61ef74b899ac029022748d0435",
               "0c2cfafcba21e7170a0bd9707b98b189290e836d6b61180a3d1135c0ef53020c"),
}
TAGS = dict(schema_version=1, medallion_layer="silver", epistemic_class="modelled_scenario")
SEED = 42


def check(ok, why):
    if not ok:
        raise ValueError(why)


def digest(raw):
    return sha256(raw).hexdigest()


def encode(obj):
    return json.dumps(obj, allow_nan=False, sort_keys=True, separators=(",", ":"))


def stamp(obj):
    return digest(encode(obj).encode())


def revision(path):
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=path, text=True).strip()


def check_tree(path, pin):
    commit, lock = pin
    check(revision(path) == commit and (path / "Cargo.lock").is_file()
          and digest((path / "Cargo.lock").read_bytes()) == lock
          and Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"],
                                           cwd=path, text=True).strip()).resolve() == path
          and not subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=all"],
                                          cwd=path), "expected a clean checkout at the pinned provider lock")


def build(name, root, target):
    path = root / name
    check_tree(path, PINS[name])
    env = dict(os.environ, RUSTUP_TOOLCHAIN="1.100.1", RUSTUP_AUTO_INSTALL="0",
               CARGO_NET_OFFLINE="true", CARGO_TARGET_DIR=str(target), CARGO_INCREMENTAL="0",
               CARGO_PROFILE_DEV_DEBUG="0", PYO3_PYTHON=sys.executable)
    check(subprocess.check_output(["rustc", "--version"], env=env, cwd=path,
                                  text=True).split()[1] == "1.100.1", "unexpected compiler")
    subprocess.run(["cargo", "build", "--offline", "--locked", "--lib", "--jobs", "2",
                    "-p", name.lower() + "-python"], cwd=path, env=env, check=True)
    native = "_" + name.lower() + "_native"
    spec = importlib.util.spec_from_file_location(native, target / "debug" / ("lib" + native + ".so"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fits(pop, rows, margins, total, *, trace, protected=False, limit=100):
    config = dict(schema_version=1, max_iterations=limit, seed=SEED, tolerance=1e-9,
                  total_population_target=total, protected_strata_present=protected)
    dims = [dict(dimensions=[dim], targets=[dict(keys=[k], target=n) for k, n in items.items()])
            for dim, items in margins.items()]
    columns = dict(n_rows=len(rows), cardinalities={k: len(v) for k, v in margins.items()},
                   columns={k: [list(v).index(r[k]) for r in rows] for k, v in margins.items()})
    targets = [dict(dimension=k, targets=list(v.values())) for k, v in margins.items()]
    return [
        wire.call(PINS, trace, pop, "synthesize_ipf_json", rows, dims, config),
        wire.call(PINS, trace, pop, "synthesize_ipf_columnar_json", columns, targets, config),
    ]


def verify_fit(result, expected, protected):
    weights, receipt = result["weights"], result["receipt"]
    check(receipt.items() >= TAGS.items() and receipt["public_promotion_hold"] is protected
          and receipt["converged"] is True and 0 <= receipt["max_marginal_residual"] <= 1e-9
          and abs(receipt["total_weight"] - sum(expected)) <= 1e-8, "fit metadata")
    check(all(abs(w - exact) <= 1e-8 for w, exact in zip(weights, expected, strict=True)), "cell mismatch")


def verify_failed(result):
    receipt = result["receipt"]
    check(receipt["converged"] is False and receipt["public_promotion_hold"] is True,
          "unconverged fit must stay on hold")


def verify_shared(population, key):
    """Check the two-area witness before any use of an agent or a place."""
    agents = population["agents"]
    layers = ["base_pop", "household", "school", "work", "shared_space", "address"]
    # Reproduce the pinned Rust struct order for the provider's own output digest.
    keys = ("agent_id", "area_id", "age_group", "household_id", "school_id",
            "workplace_id", "shared_space_id", "address_id")
    check(len(agents) == 8 and all(set(agent) == set(keys) for agent in agents), "expected eight agents")
    native = [{k: a[k] for k in keys} for a in agents]
    output = digest(json.dumps(native, separators=(",", ":"), allow_nan=False).encode())
    meta = dict(**TAGS, upstream_cohort_sha256=key, seed=SEED, agent_count=8, household_count=4,
                assigned_layers=layers, public_promotion_hold=True, output_sha256=output)
    check(encode(population["manifest"]) == encode(meta), "held population metadata")
    # Rows arrive by area, then age group. Household indices must continue across ages.
    for i, agent in enumerate(agents):
        area = "AB"[i // 4]
        group = "child" if i in (0, 1, 2, 4) else "adult"
        location = f"{area}:{i % 4 // 2}"
        check(type(agent["agent_id"]) is int and agent["agent_id"] == i
              and agent["area_id"] == area and agent["age_group"] == group
              and agent["household_id"] == "hh:" + location and agent["address_id"] == "addr:" + location,
              "shared-area population changed")
        check(agent["school_id" if group == "adult" else "workplace_id"] is None, "wrong facility type")
    for field, place, count in (("school_id", "school-one", 1), ("workplace_id", "work-two", 2),
                                ("shared_space_id", "space-three", 3)):
        check(Counter(a[field] for a in agents) == {place: count, None: 8 - count},
              "facility limit or unmet demand changed")


def shared_areas(pop, simulator, trace, root):
    # Same held fixture as the two providers' stage_a_population_interop tests.
    rows = [dict(area_id=a, age_group=g) for a, g in product("AB", ("child", "adult"))]
    expected = [3, 1, 1, 3]
    targets = [dict(keys=[r["area_id"], r["age_group"]], target=n)
               for r, n in zip(rows, expected, strict=True)]
    constraints = [dict(dimensions=["area_id", "age_group"], targets=targets)]
    spec = dict(schema_version=1, seed=SEED, max_iterations=100, tolerance=1e-9,
                total_population_target=8, protected_strata_present=True)
    fit = wire.call(PINS, trace, pop, "synthesize_ipf_json", rows, constraints, spec)
    verify_fit(fit, expected, True)
    check(fit["weights"] == expected and stamp(fit["weights"]) == fit["receipt"]["output_sha256"],
          "shared weights or digest changed")
    counts = wire.call(PINS, trace, pop, "integerize_trs_json", fit["weights"], SEED)
    check(counts == expected, "joint counts changed")
    strata = [dict(stratum_id=r["area_id"] + "-" + r["age_group"], count=n, **r)
              for r, n in zip(rows, counts, strict=True)]
    manifest = dict(fit["receipt"], producer="populate-core", seed=SEED, draw_id=0, row_count=4,
                    dimensions=["area_id", "age_group"], integerized=True, arrow_payload_path="cohort.arrow")
    header, strata = files.transfer(root, PINS, "cohort", manifest, strata)
    key = stamp(header)
    cohort = dict(upstream_cohort_sha256=key, strata=strata,
                  public_promotion_hold=header["public_promotion_hold"])
    facilities = [dict(facility_id=label, kind=kind, area_id="A", capacity=n)
                  for label, kind, n in (("school-zero", "school", 0), ("school-one", "school", 1),
                                         ("work-two", "work", 2), ("space-three", "shared_space", 3))]
    population = wire.call(PINS, trace, simulator, "build_agent_population_json", cohort, facilities, 2, SEED)
    meta = dict(population["manifest"], arrow_payload_path="agent_population.arrow")
    header, agents = files.transfer(root, PINS, "agent_population", meta, population["agents"])
    del header["arrow_payload_path"]
    recovered = dict(manifest=header, agents=agents)
    verify_shared(recovered, key)
    return dict(manifest=key, held=True, population=stamp(recovered))


def household_checks(pop, trace):
    # Closed-form product margins are independent of either implementation's sweeps.
    parts = {
        "age_band": dict(zip(("0_14", "15_24", "25_64", "65_plus"), (220, 130, 1050, 400))),
        "household_type": dict(zip(("couple_family", "single_parent", "lone_person", "group"),
                                   (900, 300, 400, 100))),
        "tenure": dict(zip(("owned_with_mortgage", "owned_outright", "rented"), (750, 450, 500))),
    }
    rows = [dict(zip(parts, values)) for values in product(*parts.values())]
    tested = []
    for n in (1, 48, 111, 500, 5209):
        expected = [n * math.prod(Fraction(parts[d][k], sum(parts[d].values())) for d, k in row.items())
                    for row in rows]
        local = twin.generate_fnq_population(sa3_codes=("A",), households_per_sa3={"A": n})["households"]
        counts = [int(w) for w in expected]
        order = sorted(range(len(rows)), key=lambda i: counts[i] - expected[i])
        for i in order[:n - sum(counts)]:
            counts[i] += 1
        check([c["dimensions"] for c in local] == rows
              and [c["household_count"] for c in local] == counts, "largest remainder mismatch")
        margins = {d: {k: n * v / sum(m.values()) for k, v in m.items()} for d, m in parts.items()}
        for fitted in fits(pop, rows, margins, n, trace=trace):
            verify_fit(fitted, expected, False)
            trs = wire.call(PINS, trace, pop, "integerize_trs_json", fitted["weights"], SEED)
            check(sum(trs) == n and all(type(c) is int and int(w) <= c <= math.ceil(w)
                                        for c, w in zip(trs, fitted["weights"], strict=True)), "TRS total")
            tested.append([n, fitted, trs, counts])

    sparse = [dict(a=a, b=b) for a, b in (("x", "m"), ("x", "n"), ("y", "n"))]
    margins = dict(a=dict(x=6, y=4), b=dict(m=2, n=8))
    for fit in fits(pop, sparse, margins, 10, trace=trace):
        verify_fit(fit, [2, 4, 4], False)
        tested.append(fit)
    for subset, limit in [(sparse, 1), (sparse[::2], 4)]:
        for fit in fits(pop, subset, margins, 10, trace=trace, limit=limit):
            verify_failed(fit)
            tested.append(fit)
    check(wire.call(PINS, trace, pop, "integerize_trs_json", [1.9, 2.1, 1.9, 2.1], SEED) == [1, 2, 2, 3],
          "seeded TRS drift")
    return stamp(tested)


def diary_rows(population, diary):
    check(population.get("manifest", {}).get("public_promotion_hold") is False, "population hold")
    check(stamp(population) == "c22c11c7c3667752078cd2ce6f5ed49dd74481e9bf9ac538a53b9e5e35194c1b"
          and stamp(diary) == "ef7a5af1534cd3c411ad73c257cf72edf25e8c0f456659d080ab708dcde31bef",
          "expected the verified synthetic fixture only")
    codes = {"home": 1, "school": 2, "work": 3, "shared_space": 4}
    return [dict(agent_id=r["agent_id"], step=r["step"], location_code=codes[r["location_kind"]],
                 location_id=r["location_id"]) for r in diary["slots"]]


def event_schema():
    import pyarrow as pa

    return pa.schema([
        ("schema_version", pa.uint16()), ("run_id", pa.large_string()),
        ("event_id_index", pa.uint64()), ("event_id_gen", pa.uint32()),
        ("entity_id_index", pa.uint64()), ("entity_id_gen", pa.uint32()),
        ("time_ticks_hi", pa.uint64()), ("time_ticks_lo", pa.uint64()),
        ("time_scale", pa.large_string()), ("priority", pa.int32()), ("sequence", pa.uint64()),
        ("event_kind", pa.large_string()), ("status", pa.large_string()), ("payload_ref", pa.large_string()),
    ])


DIARY_RUN = "1265fea94ada1d10773626796e856290c34459619fc9a2e2678052f813b3cf8a"
EVENT_STREAM = "211b669527781b0b828139277ffda89290a33871a14e84b5ed271ad952703338"
NATIVE_REFUSALS = 9


def diary_header(manifest):
    header = encode(manifest).encode()
    check(digest(header) == DIARY_RUN, "unexpected diary manifest")
    return header


def refuse_changed_diaries(binary, manifest, payload):
    header = diary_header(manifest)

    def packet(**changes):
        return encode({**manifest, **changes}).encode() + b"\n" + payload

    original = packet()
    bad = [
        ([DIARY_RUN], original),  # a caller cannot supply the identity
        ([], packet(public_promotion_hold=True)),
        ([], packet(publication_authorised=True)),
        ([], packet(seed=42.0)),
        ([], header + payload),
        ([], original[:-1]),
        ([], original + b"\x00"),
        ([], original[:-1] + bytes([original[-1] ^ 1])),
        ([], original + payload),
    ]
    check(len(bad) == NATIVE_REFUSALS, "diary refusal count")
    for args, content in bad:
        process = subprocess.run([binary, *args], input=content, capture_output=True)
        check(process.returncode == 1 and not process.stdout
              and process.stderr == b'Error: "unverified diary"\n', "diary refusal failed")


def compare_events(message, key, slots):
    raw, result = dispatch.unpack(message, key, dispatch.EVENT, len(slots))
    check(key == DIARY_RUN and digest(raw) == EVENT_STREAM, "unexpected native diary response")
    check(result.schema.equals(event_schema(), check_metadata=True) and result.num_rows == 300, "unexpected log")
    # All 100 agents are present at tick zero. Each hour ties break in insertion order.
    events = result.to_pylist()
    for index, event in enumerate(events):
        tick, agent = divmod(index, 100)
        seq = 3 * agent + tick
        slot = slots[seq]
        check(event == dict(schema_version=2, run_id=key, event_id_index=seq, event_id_gen=seq,
                            entity_id_index=agent, entity_id_gen=0, time_ticks_hi=0, time_ticks_lo=tick,
                            time_scale="ticks", priority=0, sequence=seq, event_kind=f"custom:{slot['location_code']}",
                            status="dispatched", payload_ref=slot["location_id"]), "dispatched event mismatch")
    return digest(raw), stamp(events)


def schedule_diary(population, diary, binary):
    import pyarrow as pa
    from jsonschema import Draft202012Validator

    rows = diary_rows(population, diary)
    schema = pa.schema([pa.field(k, t, nullable=False) for k, t in (
        ("agent_id", pa.uint64()), ("step", pa.uint64()), ("location_code", pa.uint32()),
        ("location_id", pa.string()))])
    sink = pa.BufferOutputStream()
    with pa.ipc.new_stream(sink, schema) as writer:
        writer.write_table(pa.Table.from_pylist(rows, schema=schema))
    payload = sink.getvalue().to_pybytes()
    manifest = dict(**TAGS, source="syspop.activity_diary.v1", population_sha256=stamp(population),
                    diary_sha256=stamp(diary), ipc_sha256=digest(payload), public_promotion_hold=False,
                    agents=len(population["agents"]), slots=len(rows), time_step_minutes=60, seed=SEED,
                    output_schema="kairo_ecs.event_log.v2", publication_authorised=False)
    spec = json.loads(DIARY_SCHEMA.read_bytes())
    Draft202012Validator.check_schema(spec)
    Draft202012Validator(spec).validate(manifest)
    header = diary_header(manifest)
    refuse_changed_diaries(binary, manifest, payload)
    raw = subprocess.check_output([binary], input=header + b"\n" + payload,
                                  env=dict(os.environ, POLARS_MAX_THREADS="1"))
    key = digest(header)
    stream, replayed = compare_events(raw, key, rows)
    return {"manifest_sha256": key, "stream_sha256": stream, "replay_sha256": replayed}


def exchange(pop, simulator, protected, binary, trace):
    import pyarrow as pa
    from jsonschema import Draft202012Validator

    check(pa.__version__ == "27.0.0", "unexpected Arrow version")
    rows = [dict(origin=a, age=b) for a, b in product("AB", ("child", "adult"))]
    margins = dict(origin=dict(A=40, B=60), age=dict(child=30, adult=70))
    expected = [12, 28, 18, 42]
    row, col = fits(pop, rows, margins, 100, trace=trace, protected=protected)
    for fit in row, col:
        verify_fit(fit, expected, protected)
        check(fit["weights"] == expected, "nonintegral fixture")
    counts = wire.call(PINS, trace, pop, "integerize_trs_json", row["weights"], SEED)
    check(counts == expected, "integral counts changed")
    # Keep the original four distinct areas for the 100-person diary.
    strata = [dict(stratum_id=f"sX{i}", area_id=f"X{i}", age_group=r["age"], count=n)
              for i, (r, n) in enumerate(zip(rows, counts, strict=True))]
    fields = pa.schema([pa.field(k, dtype, nullable=False) for k, dtype in (
        ("stratum_id", pa.string()), ("area_id", pa.string()), ("age_group", pa.string()),
        ("count", pa.uint64()))])
    sink = pa.BufferOutputStream()
    with pa.ipc.new_file(sink, fields) as writer:
        writer.write_table(pa.Table.from_pylist(strata, schema=fields))
    payload = sink.getvalue()
    table = pa.ipc.open_file(payload).read_all()
    check(table.schema.equals(fields) and table.to_pylist() == strata, "cohort IPC drift")
    manifest = dict(**TAGS, source="invented_2_by_2", weights_sha256=stamp(row),
                    ipc_sha256=digest(payload), strata=table.to_pylist(),
                    public_promotion_hold=row["receipt"]["public_promotion_hold"])
    schema = json.loads(SCHEMA.read_bytes())
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(manifest)
    key = stamp(manifest)
    cohort = dict(upstream_cohort_sha256=key, strata=manifest["strata"],
                  public_promotion_hold=manifest["public_promotion_hold"])
    facilities = [dict(facility_id=k+s["area_id"], kind=k, area_id=s["area_id"], capacity=100)
                  for s, k in product(strata, ["school", "work", "shared_space"])]
    population = wire.call(PINS, trace, simulator, "build_agent_population_json", cohort, facilities, 2, SEED)
    agents, meta = population["agents"], population["manifest"]
    check(meta.items() >= TAGS.items() and meta["upstream_cohort_sha256"] == key
          and meta["public_promotion_hold"] is protected and meta["seed"] == SEED
          and len(agents) == meta["agent_count"] == 100 and meta["household_count"] == 50,
          "population manifest")
    check(Counter(a["household_id"] for a in agents) == {
        f"hh:X{i}:{j}": 2 for i, n in enumerate(expected) for j in range(n // 2)}, "household balance")
    check(Counter((a["area_id"], a["age_group"]) for a in agents) == {
        ("X0", "child"): 12, ("X1", "adult"): 28, ("X2", "child"): 18, ("X3", "adult"): 42},
        "age cells")
    details = {f["facility_id"]: f["kind"] for f in facilities}
    for i, a in enumerate(agents):
        child = a["age_group"] == "child"
        place = a["school_id"] if child else a["workplace_id"]
        role = "school" if child else "work"
        check(a["agent_id"] == i and a["household_id"].split(":")[1] == a["area_id"]
              and a["address_id"] == a["household_id"].replace("hh:", "addr:")
              and details[place] == role and details[a["shared_space_id"]] == "shared_space"
              and a["workplace_id" if child else "school_id"] is None, "agent layer mismatch")
    if meta["public_promotion_hold"]:
        # The diary has no governance flag. Stop before producing any such derivative.
        return {"manifest": key, "held": True, "population": stamp(population)}
    expected_slots = reference_diary(agents)
    diary = wire.call(PINS, trace, simulator, "build_activity_diary_json", agents,
                      meta["output_sha256"], SEED, 60, 3.0)
    info = diary["manifest"]
    check(info.items() >= TAGS.items() and info["upstream_population_sha256"] == meta["output_sha256"]
          and info["agent_count"] == 100 and info["seed"] == SEED
          and info["horizon_hours"] == 3 and info["time_step_minutes"] == 60
          and diary["slots"] == expected_slots, "diary mismatch")
    return {"manifest": key, "held": False, "population": stamp(population), "diary": stamp(diary),
            "events": schedule_diary(population, diary, binary)}


def reference_diary(agents):
    slots = []
    for i, agent in enumerate(agents):
        destination = (("school", agent["school_id"]) if agent["age_group"] == "child"
                       else ("work", agent["workplace_id"]))
        visits = [("home", agent["household_id"]), destination, ("shared_space", agent["shared_space_id"])]
        for step in range(3):
            kind, location = visits[(i + step) % 3]
            slots.append(dict(agent_id=i, step=step, location_kind=kind, location_id=location))
    return slots


def replay(pop, simulator, binary, root):
    trace = []
    open_case = exchange(pop, simulator, False, binary, trace)
    events = open_case.pop("events")
    # Exercise the real protected fit and population. Neither diary nor dispatch may run.
    module = sys.modules[__name__]
    with (patch.object(module, "reference_diary", wraps=reference_diary) as local,
          patch.object(module, "schedule_diary", wraps=schedule_diary) as dispatch,
          patch.object(simulator, "build_activity_diary_json", wraps=simulator.build_activity_diary_json) as native):
        held = exchange(pop, simulator, True, binary, trace)
        shared = shared_areas(pop, simulator, trace, root)
        local.assert_not_called()
        native.assert_not_called()
        dispatch.assert_not_called()
    fitted = household_checks(pop, trace)
    check(len(trace) == 39 and stamp(trace) == TRACE, "household request or response changed")
    return dict(fitting=fitted, open_case=open_case, protected=held, shared=shared), events


def receipt():
    sources = [*dispatch.SOURCES, HERE, SCHEMA, DIARY_SCHEMA, kairos.HERE, kairos.DIARY,
               ROOT / "frontier/kairos_populate_fnq_twin.py", ROOT / "frontier/provider_ipc.py",
               HERE.parent / "test_track20_households.py", Path(wire.__file__), wire.SCHEMA,
               Path(files.__file__)]
    for path in sources:
        committed = subprocess.check_output(["git", "show", "HEAD:" + str(path.relative_to(ROOT))], cwd=ROOT)
        check(committed == path.read_bytes(), "cohort receipt mismatch with committed driver or inputs")
    return {
        "status": "passed", "slice_id": "TRACK-20-PR-3",
        "consumer_revision": revision(ROOT), "consumer_python": platform.python_version(),
        "source_sha256": {str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in sources},
        "household_exchange": {"schema": wire.VERSION, "calls_per_replay": 39, "trace_sha256": TRACE,
                               "format": "arrow_ipc_stream", "public_promotion_hold": True},
        "providers": {k: {"revision": rev, "lock_sha256": lock} for k, (rev, lock) in PINS.items()},
        "rustc": "1.100.1", "pyarrow": "27.0.0", "replays": 2,
        "replay_sha256": "08b2fd5d74d738940ce34fe4e74cafbd26fce1ed4e0abd1d3035dcb6905a79fb",
        "kairos": {
            "revision": twin.KAIROS_PINNED_REVISION, "lock_sha256": kairos.LOCK_SHA256, "rustc": "1.99.1",
            "events": 300, "protected_scheduled": False, "schema": "kairo_ecs.event_log.v2",
            "native_refusals_per_replay": NATIVE_REFUSALS, "dispatch_schema": dispatch.VERSION,
            "manifest_sha256": DIARY_RUN, "stream_sha256": EVENT_STREAM,
            "replay_sha256": "9a2998f20de2030352addb93259b27249547242e5a161cbcb0e5967a5c51028e",
        },
        "shared_areas": {"agents": 8, "households": 4, "protected": True, "diary_generated": False,
                         "school_assignments": 1, "work_assignments": 2, "shared_assignments": 3},
        "failed_fits_withheld": 4,
        "held_file_checks": {"bindings": files.BINDINGS, "files_per_replay": 4, "cohort_rows": 4,
                             "agent_rows": 8, "public_promotion_hold": True},
        "household_panels": 5, "cells_per_panel": 48, "integerisation_equivalent": False,
        "synthetic_agents": 100, "households": 50, "hourly_slots": 300, "protected_diary_generated": False,
        "epistemic_class": "modelled_scenario", "empirical_status": "not_estimable",
        "mirror_retired": False, "publication_authorised": False, "care_approval": False,
    }


def compare_replays(first, second, expected):
    left, right = stamp(first), stamp(second)
    print("Cohort replay digests", left, right, file=sys.stderr)
    check(left == right and first == second, "two cohort replays differ")
    check(first["shared"] == {
        "manifest": files.BINDINGS["cohort"]["manifest_sha256"], "held": True,
        "population": "da9ef639b96341cec834bebebae60b72ce78dfc752de1b3b4a7012bbb6427369",
    }, "held population summary changed")
    # The 100-person cases and all fits must still reproduce #267. Only the
    # eight-person case changed parent from the strata to the file manifest.
    previous = dict(strata="1721a273e2a7ab1f43dbc39e7d434396016b565c38e8041964a6fc19af2a30a9",
                    held=True, population="56e0f7ee8902a3984dddb0bfae65b4cc8f750747af5163275cb0cd482d16c896")
    check(stamp(dict(first, shared=previous)) ==
          "57c9b506c46f58f38c5d1888be6df619d60789916ce34b3235e55205fe27a638",
          "prior cohort comparison changed")
    if left != expected:
        # Only these aggregate digests and hold flags are safe to retain.
        print("Other cohort digests", encode({k: first[k] for k in ("fitting", "open_case", "protected")}),
              file=sys.stderr)
        raise ValueError("cohort replay differs from the reviewed digest")


def verify(root, scheduler):
    kairos.checked_provider(scheduler)
    with TemporaryDirectory() as temp:
        pop, simulator = [build(n, root, Path(temp) / n) for n in PINS]
        binary = kairos.build(scheduler, Path(temp) / "kairos", source=kairos.DIARY)
        first, events = replay(pop, simulator, binary, root)
        second, replayed = replay(pop, simulator, binary, root)
    kairos.checked_provider(scheduler)
    for name, pin in PINS.items():
        check_tree(root / name, pin)
    result = receipt()
    compare_replays(first, second, result["replay_sha256"])
    hashes = {key: result["kairos"][key] for key in ("manifest_sha256", "stream_sha256", "replay_sha256")}
    check(events == replayed == hashes,
          "unexpected Kairos diary replay")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--provider-root", type=Path)
    mode.add_argument("--check-receipt", type=Path)
    mode.add_argument("--wheel-pins", action="store_true")
    parser.add_argument("--kairos-root", type=Path)
    args = parser.parse_args()
    if bool(args.provider_root) != bool(args.kairos_root):
        parser.error("supply --provider-root and --kairos-root together")
    check(platform.python_version() == "3.15.1", "requires Python 3.15.1")
    if args.check_receipt is not None:
        raw = args.check_receipt.read_bytes()
        check(raw == (json.dumps(receipt(), indent=2) + "\n").encode(), "cohort receipt mismatch")
        print("Checked cohort receipt", digest(raw))
    elif args.wheel_pins:
        from tools.verify_python_wheels import locked_packages
        packages = locked_packages(ROOT)
        for name in ("pyarrow", "jsonschema", "jsonschema-specifications", "attrs", "referencing", "rpds-py"):
            version, files = packages[name]
            print(name + "==" + version, *("--hash=" + h for _, h in sorted(files.values())))
    else:
        print(json.dumps(verify(args.provider_root.resolve(), args.kairos_root.resolve()), indent=2))

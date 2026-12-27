# SPDX-License-Identifier: Apache-2.0
"""Controlled evidence lookup on one frozen synthetic network. No natural language model."""
from hashlib import sha256 as hash_bytes
from itertools import product
import json
from statistics import median
from time import perf_counter_ns

from source_readiness import sha256, strict_json
from temporal_graph import FIXTURE, ROOT, no_symlink_components, pinned_source, require
import temporal_routes as routes

PROTOCOL = ROOT / "conductor/tracks/track_26_graph_projection_and_optional_retrieval_20261223/retrieval"
ADJUDICATION = "ebe220bcb975ad16f347c10cb394bdfdfbaaae5a085f97fb279ddb0f6f5663f1"
ROUTE_DECISION = routes.RECEIPT.with_name("pr2-route-decision.json")
ROUTE_SHA = "6b6475be31b91b24efcbf2cd1dcb4c218b18926ecea4ffb304d92f705c4e5069"


def encode(data):
    return json.dumps(data, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()


def digest(data):
    return hash_bytes(encode(data)).hexdigest()


def check(path, checksum):
    require(sha256(no_symlink_components(path)) == checksum, "changed file: " + path.name)


def protocol():
    check(PROTOCOL / "adjudication.json", ADJUDICATION)
    header = strict_json(PROTOCOL / "adjudication.json")
    for name in ("queries.txt", "protocol.md"):
        check(PROTOCOL / name, header["files"][name])
    check(routes.RECEIPT, routes.RECEIPT_SHA256)
    check(ROUTE_DECISION, ROUTE_SHA)
    received = strict_json(ROUTE_DECISION)
    require(received["files"] == strict_json(routes.RECEIPT)["files"], "table identities disagree")
    for name, value in received["accepted_files_sha256"].items():
        if name.startswith(("fixtures/", "tools/")):
            check(ROOT / name, value)
    questions = (PROTOCOL / "queries.txt").read_text().splitlines()
    # Strip question numbers before passing prompts into either method.
    prompts = [line.split(" ", 1)[1] for line in questions]
    require(len(set(prompts)) == len(prompts) == 32, "question inventory drift")
    return header, prompts


def make_index(load):
    """Time loading and assembly. Fail closed before returning any unverified index."""
    source = provenance()
    begin = perf_counter_ns()
    rows, edges = load()
    ordered = sorted(rows, key=routes.key)
    links = [e for e in edges if e["relation"] == "requires_power"]
    power = {e["id"]: e["target"] for e in links}
    paths = {}
    for row in ordered:
        ids = row["path"].split(">") if row["path"] else []
        paths[" ".join(routes.key(row))] = (row["status"], ids)
    index = {"paths": paths, "power": power, "lineage": source}
    elapsed = perf_counter_ns() - begin

    require(digest(ordered) == routes.CELLS_SHA256, "unverified routes")
    expected = {e["id"]: e["target"] for e in strict_json(FIXTURE / "network.json")["edges"]
                if e["relation"] == "requires_power"}
    require(len(links) == 5 and power == expected, "incomplete power inventory")
    for row in ordered:
        if row["path"] and row["mode"] == "digital":
            require(all(k in power for k in row["path"].split(">")[-2:]), "missing power tie")
    return index, elapsed


def provenance():
    source = pinned_source()
    return dict(source_release_id=source["source_release_id"], source_sha256=source["sha256"],
                licence=source["licence_name"], terms_sha256=source["terms_sha256"])


def access(paths):
    success = []
    for mode, pair in zip(routes.MODES, (paths[:2], paths[2:]), strict=True):
        states = {s for s, _ in pair}
        if "available" in states:
            success.append(mode)
        elif states & {"unknown", "suppressed"}:
            return "unresolved"
    if len(success) == 1:
        return success[0]
    return "both" if success else "neither"


def answer(index, query):
    """Resolve an exact phrase. An incomplete request never becomes a wider search."""
    words = query.split(" ")
    paths = index["paths"]
    source = index["lineage"]
    declined = {"answer": "declined", "edges": []}
    evidence = []
    if query in ("lineage release", "lineage licence"):
        value = source["licence" if words[1] == "licence" else "source_release_id"]
    elif words[0] == "path" and len(words) == 6:
        route = paths.get(" ".join(words[1:]))
        if not route:
            return declined
        value, ids = route
        evidence += ids
    elif words[0] == "access" and len(words) == 4:
        prefix = " ".join(words[1:])
        frame = [paths.get(f"{prefix} {m} {c}") for m, c in product(routes.MODES, routes.CLINICS)]
        if None in frame:
            return declined
        value = access(frame)
        evidence = [eid for _, ids in frame for eid in ids]
    elif words[0] == "power" and len(words) == 4:
        _, time, area, clinic = words
        route = paths.get(f"{time} reference {area} digital {clinic}")
        if not route:
            return declined
        _, ids = route
        evidence += ids
        value = "+".join(sorted({index["power"][k] for k in ids[-2:]})) if ids else "no_path"
    else:
        return declined
    return {"answer": value, "edges": sorted(set(evidence)), "lineage": dict(source)}


def answer_key(header):
    path = PROTOCOL / "answers.txt"
    check(path, header["files"][path.name])
    expected = []
    for line in path.read_text().splitlines():
        _, verdict, *edges = line.split()
        row = {"answer": verdict, "edges": [] if edges == ["-"] else edges}
        if verdict != "declined":
            row["lineage"] = header["common"]
        expected.append(row)
    return expected


def grade(actual, expected):
    require(len(actual) == len(expected) == 32, "incomplete query frame")
    pairs = list(zip(actual, expected, strict=True))
    valid = [(a, b) for a, b in pairs if b["answer"] != "declined"]
    refusals = [(a, b) for a, b in pairs if b["answer"] == "declined"]

    def citations(rows):
        return {(number, edge) for number, row in enumerate(rows) for edge in row["edges"]}

    predicted, truth = citations(actual), citations(expected)
    matches = len(predicted & truth)
    retrieved = [(a, b) for a, b in valid if a["answer"] != "declined"]
    lineage_rules = sum(("lineage" in a) == ("lineage" in b)
                        and a.get("lineage") == b.get("lineage") for a, b in pairs)
    return dict(queries=len(pairs), exact_responses=sum(a == b for a, b in pairs),
                correct_answers=sum(a["answer"] == b["answer"] for a, b in retrieved),
                exact_edge_sets=sum(a["edges"] == b["edges"] for a, b in retrieved),
                complete_lineage=sum(a.get("lineage") == b["lineage"] for a, b in retrieved),
                lineage_rules_met=lineage_rules,
                valid=len(valid), answered=len(retrieved), refusals=len(refusals),
                correct_refusals=sum(a == b for a, b in refusals), expected_pairs=len(truth),
                returned_pairs=len(predicted), matched_pairs=matches,
                precision=matches / len(predicted) if predicted else 0., recall=matches / len(truth),
                coverage=len(retrieved) / len(valid), passed=actual == expected)


def timing(times):
    values = sorted(times)
    require(values and all(type(n) is int and n > 0 for n in values), "invalid elapsed times")
    return dict(count=len(times), median_ns=median(values), p95_ns=values[(95 * len(times) - 1) // 100],
                max_ns=values[-1])


def decision(eligible):
    require(len(eligible) == 2, "two independent invocations required")
    if all(v["sql"] for v in eligible):
        return "keep_sql"
    if all(not v["sql"] and v["walk"] for v in eligible):
        return "select_traversal"
    return "defer"

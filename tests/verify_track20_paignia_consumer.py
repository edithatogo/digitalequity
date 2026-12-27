# SPDX-License-Identifier: Apache-2.0
"""Prove direct consumer execution and bounded parity without a solver fallback."""
from argparse import ArgumentParser
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from verify_track19_paignia_uogto_interop import CONTROL_REVISION, reference_bytes
from frontier import paignia_credal_cofunding as pg


def previous_native():
    """The three Python/Rust bridge files and the consumer match the earlier reference edition."""
    checkout = Path(os.environ["DHE_PAIGNIA_REFERENCE_ROOT"])
    expected = {
        "paignia_credal_cofunding.py": "6112b06362c45e7a5f13e727250978936256024d5e41e68915ed69e248effee5",
        "paignia_provider.py": "261dc9b676fd5faa96f141ded6b68f153eb48af3aee6ac20bec0429c447764f5",
        "paignia_solve.rs": "1af98319a67122fced3c633b89dd758a85c1e31f7f7b1cdddb284ca3cbe833c1",
        "paignia_io.rs": "1203464cff733b9ad758f510a0bf600804124612d042714424298f6fdbabe7aa",
    }
    assert checkout.is_absolute() and checkout.resolve() != ROOT.resolve()
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=checkout, text=True).strip() == (
        "6a6a79557f8afec96f767b72a4449ddbe2ab8a2e")
    for name, digest in expected.items():
        assert hashlib.sha256((checkout / "frontier" / name).read_bytes()).hexdigest() == digest
    return checkout / "frontier" / "paignia_credal_cofunding.py"


def check_native(current, earlier):
    """Project away only the additional diagnostics and recompute the earlier digest."""
    import copy

    old = copy.deepcopy(current)
    for game in old["games"].values():
        ce = game["correlated_equilibrium"]
        assert ce["certificate"]["independently_checked"] is True
        for key in ("mass_multiplier", "incentives", "nonnegativity", "independently_checked"):
            del ce["certificate"][key]
        assert len(ce["primal_diagnostics"].pop("incentives")) == 4
    payload = {"grid_divisions": old["grid_divisions"], "games": old["games"]}
    old["deterministic_replay_sha256"] = hashlib.sha256(
        json.dumps(payload, sort_keys=True, allow_nan=False).encode()).hexdigest()
    assert earlier == (json.dumps(old, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    return hashlib.sha256(earlier).hexdigest()


def verify(paignia, uogto):
    """Replay each typed call directly through the Rust examples on the JSON route."""
    import struct
    from frontier import paignia_exchange as wire
    from frontier import provider_ipc as ipc

    pairs = []
    original = wire.dispatch

    def observed(work, method, raw, identity):
        reply = original(work, method, raw, identity)
        body = wire.unpack(method, raw)
        assert identity == ipc.digest(body)
        crate = "io" if method == "annotate" else "solve"
        command = ["cargo", "run", "--locked", "--offline", "--quiet",
                   "--manifest-path", f"crates/paignia-{crate}/Cargo.toml", "--example", f"dhe_{crate}"]
        if crate == "solve":
            command.extend(["--features", "correlated-equilibrium"])
        if method == "optimize":
            # Independent encoding for the JSON example, which reads unsigned words.
            for matrix in body["game"].values():
                for row in matrix:
                    row[:] = struct.unpack(">QQ", struct.pack(">dd", *row))
        direct = subprocess.check_output(command, input=json.dumps(body, allow_nan=False).encode(),
                                         cwd=work, timeout=480, env={**os.environ, "CARGO_NET_OFFLINE": "true",
                                                                   "RUSTUP_TOOLCHAIN": "1.100.1"})
        assert ipc.encode(json.loads(direct)) == ipc.encode(wire.unpack(method, reply, identity))
        pairs.append((method, hashlib.sha256(raw).hexdigest(), hashlib.sha256(reply).hexdigest()))
        return reply

    with patch.object(wire, "dispatch", observed):
        result = compare(paignia, uogto)
    assert sorted(item[0] for item in pairs) == sorted(list(wire.METHODS) * 8)
    result["exchange"] = {
        "manifest": "dhe.paignia.exchange.v1", "schema": "2020-12", "format": "arrow_ipc_stream",
        "public_promotion_hold": True, "pairs": len(pairs), "direct_replays": len(pairs),
        "pairs_sha256": ipc.digest(pairs),
    }
    assert result["exchange"]["pairs_sha256"] == (
        "2d0f132894e20ca13744f905244937b721adb4f259c8d6875c14d2faaa09cae9")
    return result


def compare(paignia, uogto):
    if sys.version_info[:3] != (3, 15, 1) or not __debug__:
        raise RuntimeError("requires consumer Python 3.15.1 and assertions")
    paths = ("frontier/paignia_credal_cofunding.py", "frontier/paignia_provider.py",
             "frontier/paignia_solve.rs", "frontier/paignia_io.rs",
             "frontier/paignia_exchange.py", "frontier/paignia-exchange.schema.json",
             "frontier/provider_ipc.py", "tests/test_track19_paignia_cofunding.py",
             "tests/verify_track19_paignia_uogto_interop.py",
             "tests/verify_track20_paignia_consumer.py", ".github/workflows/track20-dapane-discount-receiving.yml")
    checks = []
    # At each endpoint the row and column payoff differences are linear in
    # the opponent's first share. Their signs across the hull give these
    # retained counts. In each representative game (0, 0) is strictly
    # incentive compatible and attains the largest joint payoff.
    benchmarks = {
        "mbsp_uomo_coinvestment_disclosure": (12.875, {1: 1, 7: 13, 16: 22, 32: 42}),
        "commonwealth_state_cost_shifting": (13.25, {1: 1, 7: 49, 16: 256, 32: 1024}),
    }
    from tempfile import TemporaryDirectory

    previous = previous_native()
    controls, native = {}, {}
    assert not hasattr(pg, "_extrema_at") and not hasattr(pg, "_solve_linear_4x4")
    for grid in (1, 7, 16, 32):
        raw = reference_bytes(grid)
        controls[str(grid)] = hashlib.sha256(raw).hexdigest()
        reference = json.loads(raw)
        with (patch.object(pg, "enclose_credal_nash_2x2", side_effect=AssertionError("local enclosure")),
              patch.object(pg, "solve_correlated_equilibrium_2x2", side_effect=AssertionError("local CE")),
              patch.object(pg, "build_uogto_game_annotation", side_effect=AssertionError("local annotation"))):
            result = pg.run_cofunding_pipeline(grid_divisions=grid, paignia_root=paignia, uogto_root=uogto)
        assert set(result) == set(reference) | {"provider_execution"}
        execution = result["provider_execution"]
        assert execution["ontology_entailment_claimed"] is False
        assert execution["normal_form_class_declared_in_core"] is False
        assert result["synthetic_demonstration"] is True
        assert result["analytical_admission"] is False and result["epistemic_class"] == "modelled_scenario"
        assert result["track_11_causal_status"] == result["track_11_economic_status"] == "not_estimable"
        assert result["care_governance_receipt_required_for_first_nations_promotion"] is True
        with TemporaryDirectory() as tmp:
            def invoke(script, name):
                out = Path(tmp) / name
                subprocess.run([sys.executable, "-I", "-B", str(script), "--offline",
                                "--paignia-root", str(paignia.resolve()), "--uogto-root", str(uogto.resolve()),
                                "--grid-divisions", str(grid), "--output", str(out)],
                               capture_output=True, check=True, timeout=480)
                return out.read_bytes()

            current = invoke(pg.__file__, "current.json")
            assert current == (json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
            prior = check_native(result, invoke(previous, "earlier.json"))
            native[str(grid)] = {"before": prior, "after": hashlib.sha256(current).hexdigest()}
        assert all(result[k] == v for k, v in reference.items() if k not in ("deterministic_replay_sha256", "games"))
        assert set(result["games"]) == set(reference["games"]) == set(pg.default_australian_games())
        for name, game in result["games"].items():
            mirror = reference["games"][name]
            assert game["credal_nash_enclosure"] == mirror["credal_nash_enclosure"]
            assert game["point_arpu_opex_claimed"] is False
            assert set(game) == set(mirror)
            for field in ("game_id", "title", "point_arpu_opex_claimed", "paignia_requests"):
                assert game[field] == mirror[field]
            ce = game["correlated_equilibrium"]
            oracle = mirror["correlated_equilibrium"]
            assert ce["joint_distribution_exact"] is None and ce["certificate"]["within_tolerance"] is True
            err = abs(ce["objective_value"] - oracle["objective_value"])
            assert err <= 1e-8
            assert all(abs(ce["joint_distribution"][key] - value) <= 1e-8
                       for key, value in oracle["joint_distribution"].items())
            optimum, counts = benchmarks[name]
            assert oracle["objective_value"] == optimum
            assert game["credal_nash_enclosure"]["retained_cells"] == counts[grid]
            assert ce["certificate"]["independently_checked"] is True
            for side in ("row", "column"):
                assert abs(ce["expected_payoffs"][side] - oracle["expected_payoffs"][side]) <= 1e-8
            assert ce["certificate"]["dual_nonnegative"] is True
            assert ce["primal_diagnostics"]["within_tolerance"] is True
            doc, original = game["uogto_annotation"], mirror["uogto_annotation"]
            assert doc["@id"] == original["@id"] and doc["dcterms:title"] == original["dcterms:title"]
            assert doc["paignia:pinnedRevision"] == original["uogto:pinnedRevision"]
            assert doc["@context"]["uogto"] == "https://w3id.org/uogto/core#"
            for player, old in zip(doc["uogto:hasPlayer"], original["uogto:players"], strict=True):
                assert player["@id"] == old["@id"] and player["paignia:label"] == old["uogto:label"]
                for action, prior in zip(player["paignia:actions"], old["uogto:actions"], strict=True):
                    assert action["@id"] == prior["@id"] and action["paignia:label"] == prior["uogto:label"]
            checks.append({"game": name, "grid": grid, "objective_abs_error": err,
                           "retained_cells": game["credal_nash_enclosure"]["retained_cells"],
                           "replay_sha256": result["deterministic_replay_sha256"]})
    bindings = {}
    for name in paths:
        raw = (ROOT / name).read_bytes()
        if subprocess.check_output(["git", "show", "HEAD:" + name], cwd=ROOT) != raw:
            raise ValueError("uncommitted Paignia comparison input")
        bindings[name] = hashlib.sha256(raw).hexdigest()
    return {"status": "passed", "scope": "synthetic modelled scenarios", "checks": checks,
            "consumer": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "control_revision": CONTROL_REVISION, "control_sha256": controls,
            "cli_matches": True, "native_sha256": native, "sources": bindings,
            "provider_pins": result["provider_pins"], "execution": result["provider_execution"],
            "python": platform.python_version(), "rust": subprocess.check_output(
                ["rustc", "+1.100.1", "--version"], text=True).strip(),
            "actions": {key: os.getenv("GITHUB_" + key) for key in
                        ("REPOSITORY", "RUN_ID", "RUN_ATTEMPT", "JOB", "EVENT_NAME", "SHA")},
            "scientific_admission": False, "publication_authorised": False}


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--paignia-root", type=Path, required=True)
    parser.add_argument("--uogto-root", type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.paignia_root, args.uogto_root)
    raw = (json.dumps(result, indent=2, allow_nan=False) + "\n").encode()
    for key in ("control_sha256", "native_sha256", "checks", "exchange", "rust"):
        print("Paignia", key, json.dumps(result[key], separators=(",", ":")), file=sys.stderr)
    print("Checked Paignia consumer receipt", hashlib.sha256(raw).hexdigest(), file=sys.stderr)
    sys.stdout.buffer.write(raw)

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
sys.path.insert(0, str(ROOT))
from frontier import paignia_credal_cofunding as pg


def verify(paignia, uogto):
    if sys.version_info[:3] != (3, 15, 1) or not __debug__:
        raise RuntimeError("requires consumer Python 3.15.1 and assertions")
    paths = ("frontier/paignia_credal_cofunding.py", "frontier/paignia_provider.py",
             "frontier/paignia_solve.rs", "frontier/paignia_io.rs",
             "tests/verify_track20_paignia_consumer.py", ".github/workflows/track20-dapane-discount-receiving.yml")
    checks = []
    for grid in (1, 7, 32):
        reference = pg.run_cofunding_pipeline(grid_divisions=grid)
        with (patch.object(pg, "enclose_credal_nash_2x2", side_effect=AssertionError("local enclosure")),
              patch.object(pg, "solve_correlated_equilibrium_2x2", side_effect=AssertionError("local CE")),
              patch.object(pg, "build_uogto_game_annotation", side_effect=AssertionError("local annotation"))):
            result = pg.run_cofunding_pipeline(grid_divisions=grid, paignia_root=paignia, uogto_root=uogto)
        assert all(result[k] == v for k, v in reference.items() if k not in ("deterministic_replay_sha256", "games"))
        assert set(result["games"]) == set(reference["games"]) == set(pg.default_australian_games())
        for name, game in result["games"].items():
            mirror = reference["games"][name]
            assert game["credal_nash_enclosure"] == mirror["credal_nash_enclosure"]
            assert game["point_arpu_opex_claimed"] is False
            assert game["paignia_requests"] == mirror["paignia_requests"]
            ce = game["correlated_equilibrium"]
            oracle = mirror["correlated_equilibrium"]
            assert ce["joint_distribution_exact"] is None and ce["certificate"]["within_tolerance"] is True
            err = abs(ce["objective_value"] - oracle["objective_value"])
            assert err <= 1e-8
            assert all(abs(ce["joint_distribution"][key] - value) <= 1e-8
                       for key, value in oracle["joint_distribution"].items())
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
    return {"status": "passed", "scope": "synthetic modelled scenarios", "checks": checks,
            "consumer": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "sources": {path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest() for path in paths},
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
    print(json.dumps(verify(args.paignia_root, args.uogto_root), indent=2, allow_nan=False))

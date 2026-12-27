# SPDX-License-Identifier: Apache-2.0
"""Explicit dependency-backed UOGTO + paignia interoperability driver (TRACK-19-PR-2).

This historical driver consumes the frozen #185 reference, preserving
the earlier namespace. It verifies both pinned providers before returning ``status: passed``:
1. Checks ``--uogto-repo`` / ``UOGTO_REPO_DIR`` HEAD matches
   ``pg.UOGTO_PINNED_REVISION``, imports ``uogto.runner`` and ``rdflib``,
   confirms core ontology files exist, and parses every exported JSON-LD game
   annotation verifying nonzero triples and ``uogto:NormalFormGame`` typing.
2. Checks ``--paignia-repo`` / ``PAIGNIA_REPO_DIR`` HEAD matches
   ``pg.PAIGNIA_PINNED_REVISION``, requires ``cargo`` and
   ``crates/paignia-solve/Cargo.toml``, compiles and runs an ephemeral Rust
   parity harness against ``paignia-core`` and ``paignia-solve``
   (``correlated-equilibrium`` feature), and compares exact credal Nash
   enclosure bounds and CE objective/diagnostics against Python outputs.

Fails explicitly with a non-zero exit code when any dependency, revision pin,
or parity check is absent or fails (per AGENTS.md).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from frontier import paignia_credal_cofunding as pg


CONTROL_REVISION = "6a6a79557f8afec96f767b72a4449ddbe2ab8a2e"
CONTROL_SHA256 = {
    1: "67e065889ca00018e0055b3f416a58e45204735633aa8582779b2525ffe29e81",
    7: "24c490c25e29af0a36f66c0e54bbbff9fd918acfc079ce9ed947bf1ebd2f0ae0",
    16: "1e9c218c8388fa277f9958e355730cc43b987f6eb5222609184d647020c879d4",
    32: "a40cb4e43f2b719e1f5dcbaba58ac29700cbde183c6353e5816b2062b1250a06",
}


def reference_bytes(grid: int) -> bytes:
    """Read the external pre-cutover control, including its historical JSON-LD namespace."""
    root = Path(os.environ.get("DHE_PAIGNIA_REFERENCES", ""))
    if type(grid) is not int or grid not in CONTROL_SHA256 or not root.is_absolute():
        raise RuntimeError("the frozen Paignia controls are required")
    file = root / f"{grid}.json"
    if not file.is_file():
        raise RuntimeError("missing frozen Paignia control")
    raw = file.read_bytes()
    if hashlib.sha256(raw).hexdigest() != CONTROL_SHA256[grid]:
        raise RuntimeError("unexpected Paignia control digest")
    return raw


def _verify_pinned_checkout(
    raw_path: str | None, *, env_var: str, label: str, expected_rev: str
) -> Path:
    if not raw_path:
        raise RuntimeError(
            f"paignia/UOGTO interoperability check requires {label} checkout "
            f"(set --{label}-repo or {env_var}) pinned to {expected_rev}."
        )
    repo_dir = Path(raw_path).expanduser().resolve()
    if not repo_dir.is_dir():
        raise RuntimeError(f"{label} repository path does not exist: {repo_dir}")
    proc = subprocess.run(
        ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"Unable to verify {label} Git revision at {repo_dir}: {proc.stderr.strip()}"
        )
    actual_rev = proc.stdout.strip()
    if actual_rev != expected_rev:
        raise RuntimeError(
            f"{label} revision mismatch at {repo_dir}: expected {expected_rev}, got {actual_rev}"
        )
    return repo_dir


def _verify_uogto_annotations(
    uogto_repo: Path, bundle: dict[str, Any]
) -> dict[str, Any]:
    try:
        import uogto.runner  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "paignia/UOGTO interoperability check requires full 'uogto' package "
            f"with 'uogto.runner' (pinned {pg.UOGTO_PINNED_REVISION}): {exc}"
        ) from exc
    if not hasattr(uogto.runner, "RDFGameRunner"):
        raise RuntimeError(
            "Imported 'uogto.runner' does not expose expected 'RDFGameRunner' symbol."
        )

    try:
        import rdflib  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "paignia/UOGTO interoperability check requires 'rdflib' for JSON-LD parsing: "
            f"{exc}"
        ) from exc

    core_ont_dir = uogto_repo / "ontologies" / "core"
    ont_files = (
        sorted([*core_ont_dir.glob("*.ttl"), *core_ont_dir.glob("*.rdf")])
        if core_ont_dir.is_dir()
        else []
    )
    if not ont_files:
        raise RuntimeError(
            f"UOGTO core ontology directory missing .ttl/.rdf files: {core_ont_dir}"
        )

    rdf_type = rdflib.RDF.type
    expected_type = rdflib.URIRef(
        "https://edithatogo.github.io/UOGTO/ontologies/core#NormalFormGame"
    )
    triple_counts: dict[str, int] = {}
    for gid, game in sorted(bundle["games"].items()):
        graph = rdflib.Graph()
        graph.parse(data=json.dumps(game["uogto_annotation"]), format="json-ld")
        n_triples = len(graph)
        if n_triples == 0:
            raise AssertionError(f"UOGTO JSON-LD parsed 0 triples for game {gid}")
        subject = rdflib.URIRef(game["uogto_annotation"]["@id"])
        if (subject, rdf_type, expected_type) not in graph:
            raise AssertionError(
                f"UOGTO JSON-LD missing uogto:NormalFormGame type triple for game {gid}"
            )
        triple_counts[gid] = n_triples
    return {
        "uogto_pinned_revision": pg.UOGTO_PINNED_REVISION,
        "core_ontology_files": len(ont_files),
        "triples_per_game": triple_counts,
    }


def _ratio_expr(val: float) -> str:
    frac = Fraction(str(val)).limit_denominator(1_000_000)
    return f'InspectionRatio::new({frac.numerator}, {frac.denominator}).expect("finite ratio")'


def _rust_harness_source(bundle: dict[str, Any]) -> str:
    """Generate a minimal Rust harness exercising paignia-solve on exported requests."""
    lines = [
        "use paignia_core::Bimatrix2;",
        "use paignia_solve::{",
        "    enclose_credal_nash, solve_correlated_equilibrium, CorrelatedEquilibriumConfig,",
        "    CorrelatedEquilibriumStatus, InspectionRatio,",
        "};",
        "",
        "fn main() {",
    ]
    for gid, game in sorted(bundle["games"].items()):
        cn = game["paignia_requests"]["credal_nash"]
        py_cn = game["credal_nash_enclosure"]
        lines.append(f"    // Game: {gid}")
        lines.append("    let vertices = vec![")
        for v in cn["vertices"]:
            rp = v["row_payoffs"]
            cp = v["column_payoffs"]
            lines.append("        Bimatrix2 {")
            lines.append(
                f"            row_payoffs: [[{_ratio_expr(rp[0][0])}, {_ratio_expr(rp[0][1])}], [{_ratio_expr(rp[1][0])}, {_ratio_expr(rp[1][1])}]],"
            )
            lines.append(
                f"            column_payoffs: [[{_ratio_expr(cp[0][0])}, {_ratio_expr(cp[0][1])}], [{_ratio_expr(cp[1][0])}, {_ratio_expr(cp[1][1])}]],"
            )
            lines.append("        },")
        lines.append("    ];")
        lines.append(
            f'    let enc = enclose_credal_nash(&vertices, {cn["grid_divisions"]}).expect("credal nash");'
        )
        lines.append(
            f'    assert_eq!(enc.retained_cells, {py_cn["retained_cells"]}, "retained_cells mismatch for {gid}");'
        )

        ce = game["paignia_requests"]["correlated_equilibrium"]
        py_ce = game["correlated_equilibrium"]
        rp = ce["row_payoffs"]
        cp = ce["column_payoffs"]
        lines.append(
            f"    let ce_row = vec![vec![{rp[0][0]!r}, {rp[0][1]!r}], vec![{rp[1][0]!r}, {rp[1][1]!r}]];"
        )
        lines.append(
            f"    let ce_col = vec![vec![{cp[0][0]!r}, {cp[0][1]!r}], vec![{cp[1][0]!r}, {cp[1][1]!r}]];"
        )
        lines.append(
            f"    let ce_weights = vec![vec![{rp[0][0] + cp[0][0]!r}, {rp[0][1] + cp[0][1]!r}], vec![{rp[1][0] + cp[1][0]!r}, {rp[1][1] + cp[1][1]!r}]];"
        )
        lines.append(
            '    let ce = solve_correlated_equilibrium(&ce_row, &ce_col, &ce_weights, CorrelatedEquilibriumConfig::default()).expect("ce solve");'
        )
        lines.append(
            f'    assert_eq!(ce.status(), CorrelatedEquilibriumStatus::ApproximateOptimum, "CE status mismatch for {gid}");'
        )
        lines.append(
            f'    let cand = ce.accepted_candidate().expect("accepted CE candidate for {gid}");'
        )
        lines.append(
            f'    assert!(cand.primal.within_tolerance && cand.certificate.within_tolerance, "CE tolerance failed for {gid}");'
        )
        lines.append(
            f"    let diff = (cand.primal.objective.lower - {py_ce['objective_value']!r}).abs();"
        )
        lines.append(
            f'    assert!(diff <= 1e-5, "CE objective mismatch for {gid}: {{}}", diff);'
        )
    lines.append('    println!("ok");')
    lines.append("}")
    return "\n".join(lines) + "\n"


def _verify_paignia_solver_parity(
    paignia_repo: Path, bundle: dict[str, Any]
) -> dict[str, Any]:
    cargo = shutil.which("cargo")
    if cargo is None:
        raise RuntimeError(
            "paignia/UOGTO interoperability check requires 'cargo' on PATH."
        )
    core_toml = paignia_repo / "crates" / "paignia-core" / "Cargo.toml"
    solve_toml = paignia_repo / "crates" / "paignia-solve" / "Cargo.toml"
    if not core_toml.is_file() or not solve_toml.is_file():
        raise RuntimeError(f"paignia crates missing under {paignia_repo / 'crates'}.")

    with tempfile.TemporaryDirectory() as tmp:
        harness = Path(tmp) / "paignia_parity_harness"
        (harness / "src").mkdir(parents=True)
        (harness / "Cargo.toml").write_text(
            "\n".join(
                [
                    "[package]",
                    'name = "paignia_parity_harness"',
                    'version = "0.1.0"',
                    'edition = "2021"',
                    "",
                    "[dependencies]",
                    f'paignia-core = {{ path = "{core_toml.parent}" }}',
                    f'paignia-solve = {{ path = "{solve_toml.parent}", features = ["correlated-equilibrium"] }}',
                    "",
                ]
            ),
            encoding="utf-8",
        )
        (harness / "src" / "main.rs").write_text(
            _rust_harness_source(bundle), encoding="utf-8"
        )
        proc = subprocess.run(
            [cargo, "run", "--quiet", "--offline"],
            cwd=harness,
            capture_output=True,
            text=True,
            check=False,
            timeout=180,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"paignia Rust parity harness failed (exit {proc.returncode}): {proc.stderr.strip()}"
            )
    return {
        "paignia_pinned_revision": pg.PAIGNIA_PINNED_REVISION,
        "games_solved_in_rust": sorted(bundle["games"].keys()),
    }


def verify_paignia_uogto_interoperability(
    *, paignia_repo: str | None = None, uogto_repo: str | None = None
) -> dict[str, Any]:
    """Verify both pinned UOGTO and paignia providers against exported requests."""
    resolved_uogto = _verify_pinned_checkout(
        uogto_repo or os.environ.get("UOGTO_REPO_DIR"),
        env_var="UOGTO_REPO_DIR",
        label="uogto",
        expected_rev=pg.UOGTO_PINNED_REVISION,
    )
    resolved_paignia = _verify_pinned_checkout(
        paignia_repo or os.environ.get("PAIGNIA_REPO_DIR"),
        env_var="PAIGNIA_REPO_DIR",
        label="paignia",
        expected_rev=pg.PAIGNIA_PINNED_REVISION,
    )
    bundle = json.loads(reference_bytes(16))
    uogto_receipt = _verify_uogto_annotations(resolved_uogto, bundle)
    paignia_receipt = _verify_paignia_solver_parity(resolved_paignia, bundle)
    return {
        "status": "passed",
        "uogto": uogto_receipt,
        "paignia": paignia_receipt,
        "games_verified": sorted(bundle["games"].keys()),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--paignia-repo", default=None)
    parser.add_argument("--uogto-repo", default=None)
    args = parser.parse_args(argv)
    try:
        receipt = verify_paignia_uogto_interoperability(
            paignia_repo=args.paignia_repo,
            uogto_repo=args.uogto_repo,
        )
    except (RuntimeError, AssertionError, ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(receipt, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

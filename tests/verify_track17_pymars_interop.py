# SPDX-License-Identifier: Apache-2.0
"""Explicit dependency-backed pymars 1.0 interoperability verification driver.

Unlike pure-stdlib contract tests, this driver requires ``numpy`` and the
pinned sibling ``edithatogo/mars`` (``pymars``) package. Missing dependencies
fail explicitly with a non-zero exit code (per AGENTS.md: missing tools,
failed checks, and absent evidence must remain failures).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from frontier import quasi_experimental_frontier as qef


def verify_pymars_interoperability(*, seed: int = 7, places: int = 9) -> dict[str, Any]:
    """Hydrate exported hinge and interaction specs directly in pymars."""
    try:
        import numpy as np
        from pymars._model_spec import spec_to_model, validate_model_spec
        from pymars.earth import Earth
    except ImportError as exc:
        raise RuntimeError(
            "pymars interoperability check requires both 'numpy' and "
            f"'pymars' (pinned edithatogo/mars {qef.MARS_PINNED_REVISION}): {exc}"
        ) from exc

    bundle = qef.build_default_synthetic_bundle(seed=seed)
    fit = qef.fit_mars_digital_cliff(bundle["mars_rows"], k_folds=5, seed=seed)
    spec = json.loads(json.dumps(qef.export_mars_model_spec(fit)))
    sample_rows = bundle["mars_rows"][:5]

    inter_spec = {
        **spec,
        "basis_terms": [
            qef._constant_term(),
            qef._interaction_term(
                qef._hinge_term(0, "drive_time", 40.0, True),
                qef._hinge_term(1, "irsd", 1000.0, False),
            ),
        ],
        "coefficients": [10.0, 0.05],
    }

    fnames = spec["feature_schema"]["feature_names"]
    x_mat = np.asarray([[row[f] for f in fnames] for row in sample_rows], dtype=float)
    tol = 10.0 ** (-places)

    checked: list[dict[str, Any]] = []
    for label, candidate in (
        ("fitted_hinge", spec),
        ("degree2_interaction", inter_spec),
    ):
        validate_model_spec(candidate)
        expected_preds = qef.predict_mars_model_spec(candidate, sample_rows)
        earth_model = spec_to_model(candidate, Earth)
        pymars_preds = earth_model.predict(x_mat).tolist()
        if len(expected_preds) != len(pymars_preds):
            raise AssertionError(
                f"{label}: prediction length mismatch "
                f"({len(expected_preds)} vs {len(pymars_preds)})"
            )
        max_abs_err = max(
            abs(a - b) for a, b in zip(expected_preds, pymars_preds, strict=True)
        )
        if max_abs_err > tol:
            raise AssertionError(f"{label}: prediction mismatch {max_abs_err} > {tol}")
        checked.append(
            {
                "case": label,
                "n_rows": len(sample_rows),
                "max_abs_error": max_abs_err,
            }
        )

    return {
        "status": "passed",
        "mars_pinned_revision": qef.MARS_PINNED_REVISION,
        "spec_version": qef.MODEL_SPEC_VERSION,
        "cases": checked,
    }


def main() -> int:
    try:
        receipt = verify_pymars_interoperability()
    except (RuntimeError, AssertionError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(receipt, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

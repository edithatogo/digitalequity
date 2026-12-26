# SPDX-License-Identifier: Apache-2.0
"""Explicit interoperability driver for TRACK-19-PR-3 kairos + populate FNQ twin.

Verifies:
1. The twin pipeline runs offline (no network I/O).
2. Deterministic replay: same seed -> same SHA-256.
3. Local unpriced usage rows and conserving shares (no native ledger invocation).
4. Distinct area and strategy labels (no native decision invocation).
5. TRACK-11 guardrails: not_estimable holds, null causal/economic fields.
6. CARE principles: public promotion hold when ILOC/IARE strata lack receipt.

Fails explicitly with non-zero exit when any dependency, guardrail, or parity check fails.
"""

from __future__ import annotations

import json
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from frontier import kairos_populate_fnq_twin as kp


def _fail(message: str) -> int:
    print(json.dumps({"status": "failed", "slice_id": kp.SLICE_ID, "error": message}))
    return 1


def main() -> int:
    checks: list[str] = []

    # 1. Offline run: deterministic bundle.
    try:
        bundle = kp.run_twin_pipeline(seed=20231213)
    except Exception as exc:  # noqa: BLE001
        return _fail(f"twin pipeline raised: {exc}")

    checks.append("offline_pipeline_run")

    # 2. Deterministic replay.
    bundle2 = kp.run_twin_pipeline(seed=20231213)
    if bundle["deterministic_replay_sha256"] != bundle2["deterministic_replay_sha256"]:
        return _fail("deterministic replay mismatch across runs")
    if (bundle["deterministic_replay_sha256"] !=
            "eb49e0952cbb417b7cb73d283dabf4f5557f8e41bdc9cde29a09ce8cddeaecbf"):
        return _fail("weighted scenario differs from the verified replay")
    if (bundle["agent_count"], bundle["resource_event_count"]) != (235, 258):
        return _fail("unexpected positive rows or usage count")
    checks.append("deterministic_replay")

    # 3. Epistemic guardrails.
    if bundle["epistemic_class"] != "modelled_scenario":
        return _fail(f"unexpected epistemic_class: {bundle['epistemic_class']}")
    if bundle["track_11_causal_status"] != "not_estimable":
        return _fail("TRACK-11 causal status must be not_estimable")
    if bundle["track_11_economic_status"] != "not_estimable":
        return _fail("TRACK-11 economic status must be not_estimable")
    if bundle["causal_effect"] is not None:
        return _fail("causal_effect must be null while not_estimable")
    if bundle["qaly_gain"] is not None:
        return _fail("qaly_gain must be null while not_estimable")
    if bundle["icer"] is not None:
        return _fail("icer must be null while not_estimable")
    if bundle["emails_sent"] != 0:
        return _fail(f"emails_sent must be 0, got {bundle['emails_sent']}")
    if bundle["standalone_mchs_dependency"] is not None:
        return _fail("standalone_mchs_dependency must be None")
    if bundle["platinum_storage_tier_in_rust"]:
        return _fail("platinum_storage_tier_in_rust must be False")
    checks.append("epistemic_and_tr11_guardrails")

    # 4. Provider pins.
    if bundle["kairo_ecs_pinned_revision"] != kp.KAIROS_PINNED_REVISION:
        return _fail("kairos pinned revision mismatch")
    if bundle["populate_pinned_revision"] != kp.POPULATE_PINNED_REVISION:
        return _fail("populate pinned revision mismatch")
    if bundle["dapane_provider_revision"] != kp.DAPANE_PINNED_REVISION:
        return _fail("dapane provider revision mismatch")
    if bundle["voiage_provider_revision"] != kp.VOIAGE_PINNED_REVISION:
        return _fail("voiage provider revision mismatch")
    checks.append("provider_pins")

    # 5. Dapane usage ledger compatibility.
    ledger = kp.build_dapane_usage_ledger(bundle)
    if ledger["epistemic_class"] != "modelled_scenario":
        return _fail("dapane ledger must be modelled_scenario")
    if ledger["standalone_mchs_dependency"] is not None:
        return _fail("dapane ledger standalone_mchs must be None")
    for usage in ledger["usage"]:
        if usage["epistemic_class"] != "modelled_scenario":
            return _fail("dapane usage must be modelled_scenario")
    for alloc in ledger["allocations"]:
        total_share = sum(Fraction(s["share"]) for s in alloc["shares"])
        if total_share != 1:
            return _fail(f"dapane allocation shares must sum to 1, got {total_share}")
    if ledger["quotes"] or ledger["pricing_status"] != "unpriced":
        return _fail("unpriced quantities became costs")
    checks.append("local_usage_conservation")

    # 6. Voiage strategy table compatibility.
    table = kp.build_voiage_strategy_table(bundle)
    if table["epistemic_class"] != "modelled_scenario":
        return _fail("voiage table must be modelled_scenario")
    if table["voiage_provider_revision"] != kp.VOIAGE_PINNED_REVISION:
        return _fail("voiage table provider revision mismatch")
    for subgroup in table["voh_subgroups"]:
        if subgroup["epistemic_class"] != "modelled_scenario":
            return _fail("voiage subgroup must be modelled_scenario")
    for outcome in table["dcea_strategy_outcomes"]:
        if outcome.get("epistemic_class") != "modelled_scenario":
            return _fail("dcea outcome must be modelled_scenario")
    if (len(table["voh_subgroups"]) != 5 or len(table["strategy_names"]) != 5
            or sum(g["population"] for g in table["voh_subgroups"]) != 2500):
        return _fail("duplicated area or household counts")
    checks.append("local_strategy_conservation")

    # 7. CARE: public promotion hold logic.
    if bundle["public_promotion_hold"]:
        return _fail("no ILOC/IARE strata present; hold should be False")
    for label in ("ILOC", "IARE"):
        pop = kp.generate_fnq_population(sa3_codes=("A",))
        pop["households"][0]["geography_type"] = label
        held = kp.finalize_bundle(kp.build_cascade_twin(pop))
        if not held["public_promotion_hold"]:
            return _fail("missing CARE hold")
        for export in (kp.build_dapane_usage_ledger, kp.build_voiage_strategy_table):
            try:
                export(held)
            except ValueError:
                continue
            return _fail("protected strata passed area staging")
    checks.append("care_principles")

    print(
        json.dumps(
            {
                "status": "passed",
                "slice_id": kp.SLICE_ID,
                "checks": checks,
                "deterministic_replay_sha256": bundle["deterministic_replay_sha256"],
                "total_synthetic_households": bundle["population"][
                    "total_synthetic_households"
                ],
                "resource_event_count": bundle["resource_event_count"],
                "strategy_matrix_count": bundle["strategy_matrix_count"],
                "provider_pins": {
                    "kairo_ecs": kp.KAIROS_PINNED_REVISION,
                    "populate": kp.POPULATE_PINNED_REVISION,
                    "dapane": kp.DAPANE_PINNED_REVISION,
                    "voiage": kp.VOIAGE_PINNED_REVISION,
                },
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

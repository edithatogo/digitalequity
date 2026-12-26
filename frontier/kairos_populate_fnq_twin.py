# SPDX-License-Identifier: Apache-2.0
"""Offline deterministic kairos + populate FNQ Cyclone Jasper twin (TRACK-19-PR-3).

Generates synthetic household scenarios using a pure-Python IPF routine
and ABS DataPack-style fixtures. The local cascade computes household
scenarios and formats resource and strategy rows for downstream consumers.
The scheduler has a separate native compatibility check. The Python
cascade itself does not call Kairos or estimate observed event timings.

This module performs zero network I/O. Raw ABS DataPack snapshots and real derived
research tables stay outside Git; only synthetic fixtures are embedded for
deterministic replay.

Pinned provider revisions (referenced, not imported at runtime):
- populate: 006fe14648fc665a0a730471a5a8664776166137 (edithatogo/populate)
- kairos:   9cae22be79cd1eb103263bc1796fd174d6974378 (edithatogo/kairos)

Guardrails:
- Australia-only (AU), public/open data only, emails_sent = 0.
- modelled_scenario only; causal_estimate refused while TRACK-11 remains
  not_estimable (null causal_effect, qaly_gain, icer).
- CARE principles: any ILOC/IARE stratum enforces a care_governance_receipt
  public-promotion hold; zero external First Nations outreach.
- Standalone mchs deprecated (standalone_mchs_dependency = None); dapane only.
- Platinum remains conceptual only (src/medallion.rs stays 3-tier).
"""

from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
import math
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "0.1"
SLICE_ID = "TRACK-19-PR-3"
COUNTRY_CODE = "AU"

KAIROS_PINNED_REVISION = "9cae22be79cd1eb103263bc1796fd174d6974378"
KAIROS_VERSION = "0.1.0"
POPULATE_PINNED_REVISION = "006fe14648fc665a0a730471a5a8664776166137"
POPULATE_VERSION = "0.1.0"
DAPANE_PINNED_REVISION = "1be40cbb801e3ce589ea06f138e09b5736688f0b"
VOIAGE_PINNED_REVISION = "6a785b8facc79b81cd4ba2edfad0624f15703e95"

# Cyclone Jasper landfall window (AEST UTC+10), matching TRACK-16-PR-1 study
# windows and Track 12 protocol bounds.
JASPER_LANDFALL_UTC = "2023-12-13T04:00:00Z"
JASPER_WINDOW_UTC = ("2023-12-12T14:00:00Z", "2023-12-18T13:59:59Z")

# Illustrative scenario identifiers, with no asserted ASGS membership or storm exposure.
FNQ_SA3_CODES = ("3150101", "3150102", "3150201", "3150301", "3150401")

MAX_IPF_ITERATIONS = 1000
IPF_TOLERANCE = Fraction(1, 10_000_000)

ALLOWED_EPISTEMIC_CLASSES = frozenset({"modelled_scenario"})
ALLOWED_GEOGRAPHY_TYPES = frozenset({"SA3", "SA1", "MESH_BLOCK", "ILOC", "IARE"})
CARE_GEOGRAPHY_TYPES = frozenset({"ILOC", "IARE"})
CASCADE_STAGES = (
    "wind_impact",
    "flood_inundation",
    "power_loss",
    "mnhp_battery_depletion",
    "tower_backhaul_loss",
    "road_severance",
    "retrieval_delay",
    "ed_surge",
)

EXACT_DECIMAL_RE = __import__("re").compile(
    r"^(?:0|[1-9][0-9]{0,14})(?:\.[0-9]{1,12})?$"
)
SHA256_RE = __import__("re").compile(r"^[0-9a-f]{64}$")
SAFE_SOURCE_ID_RE = __import__("re").compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,95}$")


def _base_holds() -> dict[str, Any]:
    return {
        "country_code": COUNTRY_CODE,
        "epistemic_class": "modelled_scenario",
        "data_policy": "public_open_data_only",
        "external_outreach": "deferred_to_roadmap",
        "emails_sent": 0,
        "raw_snapshots_in_git": False,
        "standalone_mchs_deprecated": True,
        "standalone_mchs_dependency": None,
        "platinum_storage_tier_in_rust": False,
        "analytical_admission": False,
        "track_11_causal_status": "not_estimable",
        "track_11_economic_status": "not_estimable",
        "empirical_design_accepted": False,
        "economic_model_accepted": False,
        "causal_effect": None,
        "qaly_gain": None,
        "icer": None,
        "care_governance_receipt_required_for_first_nations_promotion": True,
    }


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def parse_strict_json(raw: bytes) -> Any:
    """Parse strict UTF-8 JSON rejecting duplicate keys, NaN, and Infinity."""

    def reject_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for key, value in pairs:
            if key in out:
                raise ValueError(f"duplicate JSON key: {key}")
            out[key] = value
        return out

    def reject_constant(token: str) -> Any:
        raise ValueError(f"non-finite JSON constant rejected: {token}")

    return json.loads(
        raw.decode("utf-8"),
        object_pairs_hook=reject_duplicates,
        parse_constant=reject_constant,
    )


def parse_exact_fraction(value: Any, *, allow_zero: bool = True) -> Fraction:
    """Parse an exact non-negative decimal string, Decimal, or rational object."""
    import decimal

    require(not isinstance(value, bool), "boolean rejected as exact quantity")
    require(
        not isinstance(value, float),
        "binary float rejected; pass exact string or Decimal",
    )
    if isinstance(value, decimal.Decimal):
        require(
            value.is_finite() and value >= 0, "Decimal must be finite and non-negative"
        )
        frac = Fraction(value)
    elif isinstance(value, str):
        require(
            EXACT_DECIMAL_RE.fullmatch(value) is not None,
            f"invalid non-negative exact decimal string: {value!r}",
        )
        frac = Fraction(value)
    elif isinstance(value, dict) and set(value.keys()) == {"numerator", "denominator"}:
        num = value["numerator"]
        den = value["denominator"]
        require(
            isinstance(num, str)
            and isinstance(den, str)
            and __import__("re").fullmatch(r"[0-9]+", num) is not None
            and __import__("re").fullmatch(r"[1-9][0-9]*", den) is not None,
            "rational pair must contain non-negative integer numerator and positive denominator",
        )
        frac = Fraction(int(num), int(den))
    else:
        raise ValueError(
            f"unsupported exact number representation: {type(value).__name__}"
        )
    if not allow_zero:
        require(frac > 0, "expected strictly positive exact quantity")
    return frac


def _geography_type(row: dict[str, Any]) -> str:
    geo = row.get("geography_type", "SA3")
    require(isinstance(geo, str) and geo in ALLOWED_GEOGRAPHY_TYPES,
            f"unsupported geography_type: {geo!r}")
    return geo


def validate_care_receipt(receipt: Any) -> bool:
    if not isinstance(receipt, dict):
        return False
    rid = receipt.get("receipt_id")
    signer = receipt.get("signed_by")
    return (
        isinstance(rid, str)
        and bool(rid.strip())
        and isinstance(signer, str)
        and bool(signer.strip())
    )


# ---------------------------------------------------------------------------
# Local exact IPF reference. Provider fitting and integerisation are separate checks.
# ---------------------------------------------------------------------------


def ipf_synthesize(
    seed: list[dict[str, Any]],
    constraints: list[dict[str, Any]],
    dimensions: list[str],
    target_total: int,
    *,
    seed_id: str = "synthetic_abs_datapack",
    max_iterations: int = MAX_IPF_ITERATIONS,
    tolerance: Fraction = IPF_TOLERANCE,
) -> list[dict[str, Any]]:
    """Fit nonnegative household margins and allocate an integer total.

    Each margin describes the same population. Check absolute count errors
    after a full sweep. Rounding preserves the grand total, while individual
    integer margins can differ from the fitted fractional margins.
    """
    require(isinstance(seed, list) and len(seed) > 0, "seed table must be non-empty")
    require(isinstance(dimensions, list) and dimensions
            and all(isinstance(d, str) and d.strip() for d in dimensions)
            and len(set(dimensions)) == len(dimensions), "expected unique dimensions")
    require(type(target_total) is int and target_total > 0,
            "target_total must be a positive integer")
    require(type(max_iterations) is int and max_iterations > 0,
            "max_iterations must be a positive integer")
    require(isinstance(tolerance, Fraction) and 0 <= tolerance < 1,
            "tolerance must be an exact fraction in [0, 1)")
    require(isinstance(constraints, list) and len(constraints) == len(dimensions),
            "one marginal constraint required for each dimension")

    # Index seed members once. A missing seed category with positive mass is
    # infeasible. An unsupported zero-count category contributes no weight.
    margins = {}
    for constraint in constraints:
        require(isinstance(constraint, dict), "expected a marginal constraint")
        dim = constraint.get("dimension")
        require(dim in dimensions and dim not in margins, "unknown or repeated dimension")
        entries = constraint.get("categories")
        require(isinstance(entries, list) and len(entries) > 0, f"empty categories for {dim}")
        targets = {}
        for item in entries:
            require(isinstance(item, dict), f"invalid category for {dim}")
            key = item.get("value")
            require(type(key) in (str, int) and str(key).strip() and key not in targets,
                    f"invalid or repeated category for {dim}")
            targets[key] = parse_exact_fraction(item.get("count"))
        require(sum(targets.values()) == target_total, f"inconsistent total for {dim}")
        members = {key: [] for key in targets}
        for i, row in enumerate(seed):
            require(isinstance(row, dict) and type(row.get(dim)) in (str, int)
                    and row[dim] in targets, f"unknown seed category for {dim}")
            members[row[dim]].append(i)
        margins[dim] = [(members[key], count) for key, count in targets.items()]

    cells = [cell for dim in dimensions for cell in margins[dim]]
    weights = [Fraction(1) for _ in seed]
    for _ in range(max_iterations):
        for indices, target in cells:
            current = sum(weights[i] for i in indices)
            require(current > 0 or target == 0, "positive target has no seed support")
            if current == target:
                continue
            factor = target / current
            for i in indices:
                weights[i] *= factor
                # Sparse margins can produce exponentially growing fractions.
                require(weights[i].denominator.bit_length() <= 16384,
                        "exact IPF did not converge within its arithmetic limit")
        converged = True
        for indices, target in cells:
            fitted = sum(weights[i] for i in indices)
            require(fitted > 0 or target == 0, "positive target lost seed support")
            if abs(fitted - target) > tolerance:
                converged = False
        if converged:
            break
    else:
        raise ValueError("IPF did not converge within max_iterations")

    # Rank exact remainders. The six-decimal display field is never an input.
    counts = [math.floor(weight) for weight in weights]
    remainders = [weight - count for weight, count in zip(weights, counts, strict=True)]
    remaining = target_total - sum(counts)
    for i in sorted(range(len(seed)), key=remainders.__getitem__, reverse=True)[:remaining]:
        counts[i] += 1

    records = []
    for idx, row in enumerate(seed):
        records.append(
            {
                "household_id": f"hh-{seed_id}-{idx}",
                **({"geography_type": _geography_type(row)} if "geography_type" in row else {}),
                "sa3_code": row.get("sa3_code", "3150101"),
                "sa1_code": row.get("sa1_code", "315010101"),
                "mesh_block_code": row.get("mesh_block_code", f"MB{seed_id}-{idx:06d}"),
                "dimensions": {d: row[d] for d in dimensions},
                "household_count": counts[idx],
                "remainder_fraction": round(float(remainders[idx]), 6),
                "epistemic_class": "modelled_scenario",
                "synthetic": True,
            }
        )

    return records


def generate_fnq_population(
    *,
    sa3_codes: tuple[str, ...] = FNQ_SA3_CODES,
    households_per_sa3: dict[str, int] | None = None,
    seed: int = 20231213,
) -> dict[str, Any]:
    """Generate synthetic FNQ Mesh Block/SA1 household populations via IPF.

    Uses illustrative DataPack-style relative weights for deterministic replay.
    No actual household records, published marginal totals or patient data
    enter this fixture.
    """
    require(
        isinstance(sa3_codes, (tuple, list)) and sa3_codes
        and all(isinstance(s, str) and s and s == s.strip() for s in sa3_codes)
        and len(set(sa3_codes)) == len(sa3_codes),
        "sa3_codes must be unique non-empty strings",
    )
    if households_per_sa3 is None:
        households_per_sa3 = {s: 500 for s in sa3_codes}
    require(
        isinstance(households_per_sa3, dict)
        and set(households_per_sa3) == set(sa3_codes)
        and all(type(v) is int and v > 0 for v in households_per_sa3.values()),
        "households_per_sa3 must map SA3 codes to positive integers",
    )

    # Synthetic ABS DataPack-style seed: dimensions are age_band x household_type
    # x tenure for each synthetic area.
    age_bands = ("0_14", "15_24", "25_64", "65_plus")
    household_types = ("couple_family", "single_parent", "lone_person", "group")
    tenures = ("owned_with_mortgage", "owned_outright", "rented")

    all_records: list[dict[str, Any]] = []
    total_households = 0

    for sa3 in sa3_codes:
        n_hh = households_per_sa3[sa3]
        # Deterministic seed table: one row per dimension combination.
        seed_rows: list[dict[str, Any]] = []
        for age in age_bands:
            for htype in household_types:
                for tenure in tenures:
                    seed_rows.append(
                        {
                            "sa3_code": sa3,
                            "sa1_code": f"{sa3}01",
                            "mesh_block_code": f"MB-{sa3}-{age}-{htype}-{tenure}",
                            "age_band": age,
                            "household_type": htype,
                            "tenure": tenure,
                        }
                    )

        # The three illustrative mixes use different denominators. Normalize
        # each to the same requested number of synthetic households.
        constraints: list[dict[str, Any]] = []
        for dim, cats in (
            (
                "age_band",
                [
                    ("0_14", "220"),
                    ("15_24", "130"),
                    ("25_64", "1050"),
                    ("65_plus", "400"),
                ],
            ),
            (
                "household_type",
                [
                    ("couple_family", "900"),
                    ("single_parent", "300"),
                    ("lone_person", "400"),
                    ("group", "100"),
                ],
            ),
            (
                "tenure",
                [
                    ("owned_with_mortgage", "750"),
                    ("owned_outright", "450"),
                    ("rented", "500"),
                ],
            ),
        ):
            denominator = sum(int(value) for _, value in cats)
            constraints.append({
                "dimension": dim,
                "categories": [
                    {"value": name, "count": {"numerator": str(n_hh * int(value)),
                                              "denominator": str(denominator)}}
                    for name, value in cats
                ],
            })

        synth = ipf_synthesize(
            seed=seed_rows,
            constraints=constraints,
            dimensions=["age_band", "household_type", "tenure"],
            target_total=n_hh,
            seed_id=f"populate-{sa3}",
        )
        for rec in synth:
            rec["sa3_code"] = sa3
        all_records.extend(synth)
        total_households += sum(r["household_count"] for r in synth)

    return {
        "method": "populate/ipf",
        "populate_pinned_revision": POPULATE_PINNED_REVISION,
        "populate_version": POPULATE_VERSION,
        "seed": seed,
        "sa3_codes": list(sa3_codes),
        "total_synthetic_households": total_households,
        "households": all_records,
        "epistemic_class": "modelled_scenario",
        "synthetic": True,
        "data_origin": "synthetic_abs_datapack_fixtures_not_real_downloads",
    }


# ---------------------------------------------------------------------------
# Deterministic DES/ABM Cyclone Jasper cascade twin (pure Python, kairos-aligned)
# ---------------------------------------------------------------------------


class CascadeEvent:
    """A deterministic discrete-event in the Cyclone Jasper cascade."""

    def __init__(
        self,
        at_ticks: int,
        priority: int,
        stage: str,
        entity_id: str,
        payload: dict[str, Any],
    ) -> None:
        self.at_ticks = at_ticks
        self.priority = priority
        self.stage = stage
        self.entity_id = entity_id
        self.payload = payload


class DeterministicCascadeScheduler:
    """Minimal deterministic DES scheduler mirroring kairo-ecs DES semantics.

    Use a u64 subset of Kairos u128 ticks, i32 priorities and local stages. No FFI
    required; pure Python for offline deterministic replay.
    """

    def __init__(self, seed: int) -> None:
        self.seed = seed
        self.queue: list[CascadeEvent] = []
        self.now_ticks = 0
        self.dispatch_count = 0
        self.event_log: list[dict[str, Any]] = []

    def schedule(self, event: CascadeEvent) -> None:
        require(type(event.at_ticks) is int and self.now_ticks <= event.at_ticks < 2**64,
                "event time must be a u64 at or after the current tick")
        require(type(event.priority) is int and -2**31 <= event.priority < 2**31,
                "event priority must be an i32")
        # The caller can reuse its event while this submission is pending.
        self.queue.append(deepcopy(event))

    def run(self, max_events: int = 100_000) -> None:
        require(type(max_events) is int and 0 <= max_events < 2**64,
                "event budget must be a u64")
        if max_events == 0:
            return
        # Python's stable sort retains enqueue order for equal tick and priority,
        # including pending events left from a previous bounded run.
        self.queue.sort(key=lambda e: (e.at_ticks, e.priority))
        pending = self.queue[:max_events]
        del self.queue[:max_events]
        for event in pending:
            self.now_ticks = event.at_ticks
            self.dispatch_count += 1
            self.event_log.append(
                {
                    "at_ticks": event.at_ticks,
                    "priority": event.priority,
                    "stage": event.stage,
                    "entity_id": event.entity_id,
                    "payload": dict(event.payload),
                }
            )

    def stats(self) -> dict[str, Any]:
        return {
            "seed": self.seed,
            "now_ticks": self.now_ticks,
            "dispatched_events": self.dispatch_count,
            "pending_events": len(self.queue),
        }


def build_cascade_twin(
    population: dict[str, Any],
    *,
    seed: int = 20231213,
    care_governance_receipt: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run a deterministic Cyclone Jasper disaster-cascade twin.

    Scenario stages:
      wind_impact -> flood_inundation -> power_loss -> mnhp_battery_depletion ->
      tower_backhaul_loss -> road_severance -> retrieval_delay -> ed_surge

    The loop computes each weighted household row directly. It has no
    scheduled dispatches. Power loss, retrieval delays and ED presentations
    produce usage records. The scenario also produces a strategy matrix.

    All outputs carry epistemic_class = "modelled_scenario".
    """
    require(
        isinstance(population, dict)
        and population.get("epistemic_class") == "modelled_scenario",
        "population must be a modelled_scenario bundle from generate_fnq_population",
    )
    households = population["households"]
    require(
        isinstance(households, list) and len(households) > 0,
        "population must contain a non-empty households list",
    )

    # Validate CARE strata: ILOC/IARE require a care_governance_receipt.
    care_count = sum(_geography_type(rec) in CARE_GEOGRAPHY_TYPES for rec in households)
    receipt_valid = validate_care_receipt(care_governance_receipt)
    public_promotion_hold = care_count > 0 and not receipt_valid

    scheduler = DeterministicCascadeScheduler(seed=seed)
    agent_log: list[dict[str, Any]] = []
    stage_counts: dict[str, int] = {s: 0 for s in CASCADE_STAGES}
    resource_events: list[dict[str, Any]] = []
    strategy_matrix: list[dict[str, Any]] = []

    # Deterministic per-agent cascade driven by household index + seed.
    for idx, hh in enumerate(households):
        agent_id = hh["household_id"]
        sa3 = hh["sa3_code"]
        household_count = hh["household_count"]

        # Stage 1: wind_impact — deterministic damage probability from seed hash.
        wind_seed = f"{seed}:{agent_id}:wind"
        wind_impacted = _deterministic_bool(wind_seed, threshold=0.18)
        if wind_impacted:
            stage_counts["wind_impacted"] = (
                stage_counts.get("wind_impacted", 0) + household_count
            )

        # Stage 2: flood_inundation — SA3-dependent exposure.
        flood_seed = f"{seed}:{agent_id}:flood"
        flood_exposed = _deterministic_bool(flood_seed, threshold=0.12)
        if flood_exposed:
            stage_counts["flood_exposed"] = (
                stage_counts.get("flood_exposed", 0) + household_count
            )

        # Stage 3: power_loss — MNHP-dependent outage duration (ticks).
        power_seed = f"{seed}:{agent_id}:power"
        power_outage = _deterministic_bool(power_seed, threshold=0.30)
        power_duration_ticks = int(
            _deterministic_fraction(power_seed) * 72
        )  # up to 72h
        if power_outage:
            stage_counts["power_loss"] = (
                stage_counts.get("power_loss", 0) + household_count
            )
            resource_events.append(
                {
                    "run_id": f"track19-jasper-{seed}",
                    "knowledge_cutoff": JASPER_LANDFALL_UTC,
                    "policy": {"rounding": {"scale": 2}},
                    "usage_id": f"power-{agent_id}",
                    "usage_type": "residential_power_outage",
                    "quantity": str(power_duration_ticks),
                    "unit": "ticks",
                    "sa3_code": sa3,
                    "epistemic_class": "modelled_scenario",
                    "dapane_provider_revision": DAPANE_PINNED_REVISION,
                    "standalone_mchs_dependency": None,
                }
            )

        # Stage 4: mnhp_battery_depletion — battery draws down during outage.
        battery_depleted = power_outage and _deterministic_bool(
            f"{seed}:{agent_id}:battery", threshold=0.55
        )
        if battery_depleted:
            stage_counts["mnhp_battery_depleted"] = (
                stage_counts.get("mnhp_battery_depleted", 0) + household_count
            )
            resource_events.append(
                {
                    "run_id": f"track19-jasper-{seed}",
                    "knowledge_cutoff": JASPER_LANDFALL_UTC,
                    "policy": {"rounding": {"scale": 2}},
                    "usage_id": f"mnhp-battery-{agent_id}",
                    "usage_type": "mnhp_battery_depletion",
                    "quantity": str(power_duration_ticks // 2 or 1),
                    "unit": "ticks",
                    "sa3_code": sa3,
                    "epistemic_class": "modelled_scenario",
                    "dapane_provider_revision": DAPANE_PINNED_REVISION,
                    "standalone_mchs_dependency": None,
                }
            )

        # Stage 5: tower_backhaul_loss — tower outage affects remote SA3s more.
        tower_seed = f"{seed}:{agent_id}:tower"
        tower_outage = _deterministic_bool(tower_seed, threshold=0.40)
        if tower_outage:
            stage_counts["tower_backhaul_loss"] = (
                stage_counts.get("tower_backhaul_loss", 0) + household_count
            )

        # Stage 6: road_severance — retrieval routes cut.
        road_seed = f"{seed}:{agent_id}:road"
        road_severed = _deterministic_bool(road_seed, threshold=0.25)
        if road_severed:
            stage_counts["road_severed"] = (
                stage_counts.get("road_severed", 0) + household_count
            )

        # Stage 7: retrieval_delay — delay in ticks if roads severed + power lost.
        retrieval_delay_ticks = 0
        if road_severed or power_outage:
            retrieval_delay_ticks = int(
                _deterministic_fraction(f"{seed}:{agent_id}:retrieval") * 48
            )
            stage_counts["retrieval_delay"] = (
                stage_counts.get("retrieval_delay", 0) + household_count
            )
            resource_events.append(
                {
                    "run_id": f"track19-jasper-{seed}",
                    "knowledge_cutoff": JASPER_LANDFALL_UTC,
                    "policy": {"rounding": {"scale": 2}},
                    "usage_id": f"retrieval-{agent_id}",
                    "usage_type": "aeromedical_retrieval_delay",
                    "quantity": str(retrieval_delay_ticks),
                    "unit": "ticks",
                    "sa3_code": sa3,
                    "epistemic_class": "modelled_scenario",
                    "dapane_provider_revision": DAPANE_PINNED_REVISION,
                    "standalone_mchs_dependency": None,
                }
            )

        # Stage 8: ed_surge — ED presentation if retrieval delayed + health need.
        ed_seed = f"{seed}:{agent_id}:ed"
        ed_presentation = retrieval_delay_ticks > 0 and _deterministic_bool(
            ed_seed, threshold=0.20
        )
        if ed_presentation:
            stage_counts["ed_surge"] = stage_counts.get("ed_surge", 0) + household_count
            resource_events.append(
                {
                    "run_id": f"track19-jasper-{seed}",
                    "knowledge_cutoff": JASPER_LANDFALL_UTC,
                    "policy": {"rounding": {"scale": 2}},
                    "usage_id": f"ed-{agent_id}",
                    "usage_type": "emergency_department_presentation",
                    "quantity": "1",
                    "unit": "presentation",
                    "sa3_code": sa3,
                    "epistemic_class": "modelled_scenario",
                    "dapane_provider_revision": DAPANE_PINNED_REVISION,
                    "standalone_mchs_dependency": None,
                }
            )

        agent_log.append(
            {
                "agent_id": agent_id,
                "sa3_code": sa3,
                "household_count": household_count,
                "stages_reached": [
                    s for s in CASCADE_STAGES if stage_counts.get(s, 0) > 0
                ],
                "epistemic_class": "modelled_scenario",
            }
        )

    # Build voiage-compatible strategy matrix: one row per SA3 x policy lever.
    policy_levers = (
        "mbsp_macro_towers",
        "mnhp_hardening",
        "uomo_leo_d2d",
        "remote_community_wifi",
        "digital_health_equity_supports",
    )
    sa3_codes = population["sa3_codes"]
    for sa3 in sa3_codes:
        sa3_households = [r for r in households if r["sa3_code"] == sa3]
        sa3_total = sum(r["household_count"] for r in sa3_households)
        for lever in policy_levers:
            strategy_matrix.append(
                {
                    "sa3_code": sa3,
                    "policy_lever": lever,
                    "strategy_id": f"track19-{sa3}-{lever}",
                    "affected_households": sa3_total,
                    "modelled_impact_score": round(
                        float(_deterministic_fraction(f"{seed}:{sa3}:{lever}")), 6
                    ),
                    "epistemic_class": "modelled_scenario",
                    "voiage_provider_revision": VOIAGE_PINNED_REVISION,
                    "care_hold": public_promotion_hold,
                }
            )

    return {
        "schema_version": SCHEMA_VERSION,
        "slice_id": SLICE_ID,
        "offline": True,
        "synthetic_demonstration": True,
        "data_origin": "synthetic_abs_datapack_and_deterministic_cascade",
        "kairo_ecs_pinned_revision": KAIROS_PINNED_REVISION,
        "kairo_ecs_version": KAIROS_VERSION,
        "populate_pinned_revision": POPULATE_PINNED_REVISION,
        "populate_version": POPULATE_VERSION,
        "dapane_provider_revision": DAPANE_PINNED_REVISION,
        "voiage_provider_revision": VOIAGE_PINNED_REVISION,
        "seed": seed,
        "scheduler_stats": scheduler.stats(),
        "population": population,
        "cascade": {
            "stages": list(CASCADE_STAGES),
            "stage_counts": stage_counts,
            "landfall_utc": JASPER_LANDFALL_UTC,
            "window_utc": list(JASPER_WINDOW_UTC),
        },
        "resource_events": resource_events,
        "resource_event_count": len(resource_events),
        "strategy_matrix": strategy_matrix,
        "strategy_matrix_count": len(strategy_matrix),
        "agent_count": len(agent_log),
        "care_strata_count": care_count,
        "care_governance_receipt_supplied": receipt_valid,
        "public_promotion_hold": public_promotion_hold,
        "emails_sent": 0,
        "deterministic_replay_sha256": "",
        **_base_holds(),
    }


def _deterministic_bool(key: str, *, threshold: float) -> bool:
    """Deterministic boolean from SHA-256(key) in [0, 1)."""
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
    value = int(digest[:8], 16) / 0xFFFFFFFF
    return value < threshold


def _deterministic_fraction(key: str) -> Fraction:
    """Deterministic Fraction in [0, 1) from SHA-256(key)."""
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
    value = int(digest[:8], 16)
    return Fraction(value, 0xFFFFFFFF)


def finalize_bundle(bundle: dict[str, Any]) -> dict[str, Any]:
    """Add the deterministic replay SHA-256 to a bundle."""
    manifest = {
        "seed": bundle["seed"],
        "population_total": bundle["population"]["total_synthetic_households"],
        "resource_events": bundle["resource_events"],
        "strategy_matrix": bundle["strategy_matrix"],
        "stage_counts": bundle["cascade"]["stage_counts"],
    }
    manifest_bytes = json.dumps(manifest, sort_keys=True, allow_nan=False).encode(
        "utf-8"
    )
    bundle["deterministic_replay_sha256"] = hashlib.sha256(manifest_bytes).hexdigest()
    return bundle


def run_twin_pipeline(
    *,
    sa3_codes: tuple[str, ...] = FNQ_SA3_CODES,
    households_per_sa3: dict[str, int] | None = None,
    seed: int = 20231213,
    care_governance_receipt: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """End-to-end: synthetic FNQ population -> Jasper cascade twin -> outputs."""
    population = generate_fnq_population(
        sa3_codes=sa3_codes,
        households_per_sa3=households_per_sa3,
        seed=seed,
    )
    bundle = build_cascade_twin(
        population,
        seed=seed,
        care_governance_receipt=care_governance_receipt,
    )
    return finalize_bundle(bundle)


# ---------------------------------------------------------------------------
# Dapane-compatible usage ledger builder
# ---------------------------------------------------------------------------


def build_dapane_usage_ledger(bundle: dict[str, Any]) -> dict[str, Any]:
    """Convert cascade resource events into a dapane-compatible usage ledger.

    Mirrors frontier/dapane_adapter.py build_dapane_core_request fields so the
    ledger can be handed to dapane.evaluate_conserving_ledger.
    """
    events = bundle["resource_events"]
    quotes: list[dict[str, Any]] = []
    usage: list[dict[str, Any]] = []
    allocations: list[dict[str, Any]] = []

    for idx, ev in enumerate(events):
        usage.append(
            {
                "id": ev["usage_id"],
                "usage_type": ev["usage_type"],
                "quantity": ev["quantity"],
                "unit": ev["unit"],
                "sa3_code": ev["sa3_code"],
                "epistemic_class": ev["epistemic_class"],
            }
        )
        quotes.append(
            {
                "id": f"quote-{idx}",
                "usage_id": ev["usage_id"],
                "amount": ev["quantity"],
                "currency": "AUD",
                "epistemic_class": "modelled_scenario",
            }
        )
        allocations.append(
            {
                "usage_id": ev["usage_id"],
                "shares": [{"sa3_code": ev["sa3_code"], "share": "1.0"}],
            }
        )

    return {
        "schema_version": SCHEMA_VERSION,
        "slice_id": SLICE_ID,
        "run_id": f"track19-jasper-{bundle['seed']}",
        "knowledge_cutoff": JASPER_LANDFALL_UTC,
        "policy": {"rounding": {"scale": 2}},
        "quotes": quotes,
        "usage": usage,
        "allocations": allocations,
        "event_count": len(events),
        "dapane_provider_revision": DAPANE_PINNED_REVISION,
        "standalone_mchs_dependency": None,
        "epistemic_class": "modelled_scenario",
        **_base_holds(),
    }


# ---------------------------------------------------------------------------
# Voiage-compatible strategy table builder
# ---------------------------------------------------------------------------


def build_voiage_strategy_table(bundle: dict[str, Any]) -> dict[str, Any]:
    """Convert cascade strategy matrix into a voiage-compatible table.

    Mirrors frontier/voiage_decision_analytics.py scenario fields so the table
    can be handed to voiage.run_decision_analytics_bundle.
    """
    matrix = bundle["strategy_matrix"]
    subgroups = [
        {
            "id": row["sa3_code"],
            "label": f"FNQ SA3 {row['sa3_code']}",
            "population": row["affected_households"],
            "geography_type": "SA3",
            "country_code": COUNTRY_CODE,
            "epistemic_class": "modelled_scenario",
        }
        for row in matrix
    ]
    states = [
        {
            "id": f"{row['sa3_code']}:{row['policy_lever']}",
            "subgroup": row["sa3_code"],
            "lever": row["policy_lever"],
            "modelled_impact": row["modelled_impact_score"],
            "epistemic_class": "modelled_scenario",
        }
        for row in matrix
    ]

    return {
        "schema_version": SCHEMA_VERSION,
        "slice_id": SLICE_ID,
        "nb_2d": [],
        "strategy_names": [row["policy_lever"] for row in matrix],
        "parameter_samples": [],
        "gate_definitions": [],
        "population": bundle["population"],
        "time_horizon_years": 1,
        "nb_3d": [],
        "perspectives": [],
        "voh_subgroups": subgroups,
        "voh_states": states,
        "dcea_strata": subgroups,
        "dcea_baseline_health": 0.0,
        "dcea_strategy_outcomes": [
            {
                "id": row["strategy_id"],
                "outcome": row["modelled_impact_score"],
                "epistemic_class": "modelled_scenario",
            }
            for row in matrix
        ],
        "care_governance_receipt": None,
        "voiage_provider_revision": VOIAGE_PINNED_REVISION,
        "epistemic_class": "modelled_scenario",
        **_base_holds(),
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _no_symlink_destination(path: Path) -> Path:
    for component in (path, *path.parents):
        if component.is_symlink():
            raise ValueError(f"refusing symlink path component: {component}")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=20231213)
    parser.add_argument(
        "--sa3-codes",
        type=str,
        default=",".join(FNQ_SA3_CODES),
        help="comma-separated synthetic area labels, without verified geography",
    )
    parser.add_argument(
        "--households-per-sa3",
        type=int,
        default=500,
        help="synthetic households per illustrative area",
    )
    args = parser.parse_args(argv)

    try:
        out_path = _no_symlink_destination(args.output)
        sa3_codes = tuple(s.strip() for s in args.sa3_codes.split(","))

        bundle = run_twin_pipeline(
            sa3_codes=sa3_codes,
            households_per_sa3={s: args.households_per_sa3 for s in sa3_codes},
            seed=args.seed,
        )

        out_bytes = (
            json.dumps(bundle, indent=2, sort_keys=True, allow_nan=False) + "\n"
        ).encode("utf-8")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(out_bytes)

        print(
            json.dumps(
                {
                    "status": "ok",
                    "slice_id": SLICE_ID,
                    "epistemic_class": bundle["epistemic_class"],
                    "seed": bundle["seed"],
                    "total_synthetic_households": bundle["population"][
                        "total_synthetic_households"
                    ],
                    "resource_event_count": bundle["resource_event_count"],
                    "strategy_matrix_count": bundle["strategy_matrix_count"],
                    "care_strata_count": bundle["care_strata_count"],
                    "public_promotion_hold": bundle["public_promotion_hold"],
                    "emails_sent": bundle["emails_sent"],
                    "deterministic_replay_sha256": bundle[
                        "deterministic_replay_sha256"
                    ],
                    "output_sha256": hashlib.sha256(out_bytes).hexdigest(),
                }
            )
        )
    except (ValueError, RuntimeError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

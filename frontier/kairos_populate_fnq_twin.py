# SPDX-License-Identifier: Apache-2.0
"""Offline deterministic kairos + populate FNQ Cyclone Jasper twin (TRACK-19-PR-3).

Generates synthetic household scenarios using a pure-Python IPF routine
and ABS DataPack-style fixtures. Explicit native allocation is available
with a pinned Populate qualification receipt; the default remains local.
The local cascade computes household
scenarios and formats resource and strategy rows for downstream consumers.
The scheduler has a separate native compatibility check. The Python
cascade itself does not call Kairos or estimate observed event timings.

This module performs zero network I/O. Raw ABS DataPack snapshots and real derived
research tables stay outside Git; only synthetic fixtures are embedded for
deterministic replay.

Historical default-route references (not imported as runtime providers):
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

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

SCHEMA_VERSION = "0.2.0-draft"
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
        "publication_authorised": False,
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
            value.is_finite() and (not value.is_signed() or value.is_zero()),
            "Decimal must be finite and non-negative",
        )
        # Pure-Python Decimal comparison and as_integer_ratio() convert the
        # entire coefficient through int(str), subject to the global guard.
        # Its public tuple contains exact digits under either backend.
        _, digits, exponent = value.as_tuple()
        coefficient = 0
        for digit in digits:
            coefficient = 10 * coefficient + digit
        if not coefficient:
            frac = Fraction(0)
        elif exponent >= 0:
            frac = Fraction(coefficient * 10**exponent)
        else:
            frac = Fraction(coefficient, 10**-exponent)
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
    allocation_engine: Any = None,
    protected: bool = False,
    allocation_transcript: list | None = None,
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
    require(type(protected) is bool and (allocation_engine is not None or not protected),
            "protected allocation requires an explicitly selected native provider")
    require(allocation_transcript is None or type(allocation_transcript) is list,
            "allocation_transcript must be a list")
    if allocation_engine is not None:
        from frontier import populate_exchange as allocation

        require(target_total < 2**64 and len(seed) <= allocation.MAX_WEIGHTS,
                "outside the qualified native allocation domain")
        allocation.runtime_identity(allocation_engine)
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

    # The six-decimal display field is never an allocation input.
    remainders = [weight - weight.numerator // weight.denominator for weight in weights]
    allocation_fields = {}
    if allocation_engine is None:
        # Retained local exact policy supports larger counts and seed tables.
        counts = [math.floor(weight) for weight in weights]
        remaining = target_total - sum(counts)
        for i in sorted(range(len(seed)), key=remainders.__getitem__, reverse=True)[:remaining]:
            counts[i] += 1
    else:
        require(all(weight.denominator.bit_length() <= 16384
                    and weight.numerator.bit_length() <= 16448 for weight in weights),
                "outside the qualified native allocation domain")
        values = [dict(numerator=allocation.exact_integer_decimal(weight.numerator),
                       denominator=allocation.exact_integer_decimal(weight.denominator)) for weight in weights]
        protected = protected or any(_geography_type(row) in CARE_GEOGRAPHY_TYPES for row in seed)
        trace = []
        counts = allocation.call(allocation_engine, values, target_total,
                                 protected=protected, transcript=trace)
        request, reply = [json.loads(raw.split(b"\n", 1)[0]) for raw in trace[0]]
        allocation_fields = dict(allocation_provider_revision=allocation.REVISION,
                                 allocation_provider_version=allocation.PROVIDER_VERSION,
                                 allocation_policy=allocation.POLICY,
                                 allocation_request_sha256=request["payload_sha256"],
                                 allocation_response_sha256=reply["payload_sha256"],
                                 protected=protected, **allocation.HOLDS)
        if allocation_transcript is not None:
            allocation_transcript.extend(trace)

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
                **allocation_fields,
            }
        )

    return records


_POPULATION_SOURCE = {
    "method": "populate/ipf",
    "populate_pinned_revision": POPULATE_PINNED_REVISION,
    "populate_version": POPULATE_VERSION,
    "data_origin": "synthetic_abs_datapack_fixtures_not_real_downloads",
}
_FRAME_KEYS = {"epistemic_class", "synthetic", "sa3_codes", "households",
               "total_synthetic_households", "seed", *_POPULATION_SOURCE}
_ALLOCATION_HOLD_KEYS = {"protected", "public_promotion_hold", "publication_authorised",
                         "scientific_acceptance"}
_ALLOCATION_CELL_KEYS = {"allocation_provider_revision", "allocation_provider_version", "allocation_policy",
                         "allocation_request_sha256", "allocation_response_sha256",
                         *_ALLOCATION_HOLD_KEYS}
_CELL_KEYS = {"epistemic_class", "synthetic", "household_id", "sa3_code", "household_count",
              "geography_type", "sa1_code", "mesh_block_code", "dimensions", "remainder_fraction"}


_RESERVED_DIMENSIONS = (_FRAME_KEYS | _CELL_KEYS | _base_holds().keys()
                        | {"public_promotion_hold", "care_hold", "care_governance_receipt"})
_FRAME_KEYS |= {"allocation", *_ALLOCATION_HOLD_KEYS}
_CELL_KEYS |= _ALLOCATION_CELL_KEYS


def _check_cell_labels(row: dict[str, Any]) -> None:
    require(row.keys() <= _CELL_KEYS, "unexpected household metadata")
    dimensions = row.get("dimensions", {})
    require(isinstance(dimensions, dict), "invalid household dimensions")
    for key, value in dimensions.items():
        require(type(key) is str and key and key == key.strip()
                and type(value) in (str, int) and str(value).strip(), "invalid household category")
        if key in {"geography_type", "sa3_code", "sa1_code", "mesh_block_code"}:
            require(key in row and value == row[key], "inconsistent household geography")
        else:
            require(key not in _RESERVED_DIMENSIONS, "reserved household category")
            if _ALLOCATION_CELL_KEYS & row.keys():
                require(key not in {"allocation", *_ALLOCATION_CELL_KEYS}, "reserved native household category")
    for key in ("sa1_code", "mesh_block_code"):
        if key in row:
            require(type(row[key]) is str and row[key].strip(), "invalid household label")
    if "remainder_fraction" in row:
        value = row["remainder_fraction"]
        require(type(value) in (int, float) and 0 <= value <= 1, "invalid display remainder")


def generate_fnq_population(
    *,
    sa3_codes: tuple[str, ...] = FNQ_SA3_CODES,
    households_per_sa3: dict[str, int] | None = None,
    seed: int = 20231213,
    allocation_engine: Any = None,
    protected: bool = False,
) -> dict[str, Any]:
    """Generate synthetic household counts per illustrative area via IPF.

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
    require(type(seed) is int, "expected an integer population seed")
    require(type(protected) is bool and (allocation_engine is not None or not protected),
            "protected allocation requires an explicitly selected native provider")
    if households_per_sa3 is None:
        households_per_sa3 = {s: 500 for s in sa3_codes}
    require(
        isinstance(households_per_sa3, dict)
        and set(households_per_sa3) == set(sa3_codes)
        and all(type(v) is int and v > 0 for v in households_per_sa3.values()),
        "households_per_sa3 must map SA3 codes to positive integers",
    )
    allocation_metadata = None
    if allocation_engine is not None:
        from frontier import populate_exchange as allocation

        require(all(n < 2**64 for n in households_per_sa3.values()),
                "outside the qualified native allocation domain")
        allocation_metadata = dict(runtime=allocation.runtime_identity(allocation_engine),
                                   fitting_method="digitalequity.local_exact_ipf",
                                   fitting_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                                   exchanges=[])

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

        trace = []
        options = {} if allocation_engine is None else dict(
            allocation_engine=allocation_engine, protected=protected, allocation_transcript=trace)
        synth = ipf_synthesize(
            seed=seed_rows,
            constraints=constraints,
            dimensions=["age_band", "household_type", "tenure"],
            target_total=n_hh,
            seed_id=f"populate-{sa3}",
            **options,
        )
        if allocation_metadata is not None:
            request, response = [json.loads(raw.split(b"\n", 1)[0]) for raw in trace[0]]
            allocation_metadata["exchanges"].append(dict(sa3_code=sa3, request=request, response=response))
        for rec in synth:
            rec["sa3_code"] = sa3
        all_records.extend(synth)
        total_households += sum(r["household_count"] for r in synth)

    return {
        **_POPULATION_SOURCE,
        "seed": seed,
        "sa3_codes": list(sa3_codes),
        "total_synthetic_households": total_households,
        "households": all_records,
        "epistemic_class": "modelled_scenario",
        "synthetic": True,
        **({} if allocation_metadata is None else
           dict(allocation=allocation_metadata, protected=protected, **allocation.HOLDS)),
    }


def _allocation_context(population: dict[str, Any]) -> dict[str, Any]:
    """Check the bounded native frame and retain its independent publication hold."""
    rows = population["households"]
    metadata = population.get("allocation")
    if "allocation" not in population:
        require(not any(k in population for k in _ALLOCATION_HOLD_KEYS)
                and not any(_ALLOCATION_CELL_KEYS & row.keys() for row in rows),
                "native allocation fields require their provenance")
        return {}
    from frontier import populate_exchange as allocation

    require(type(metadata) is dict
            and metadata.keys() == {"runtime", "fitting_method", "fitting_source_sha256", "exchanges"}
            and metadata["fitting_method"] == "digitalequity.local_exact_ipf"
            and metadata["fitting_source_sha256"] == hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "changed native allocation fitting identity")
    allocation.validate_runtime_identity(metadata["runtime"])
    protected = population.get("protected")
    require(type(protected) is bool
            and all(population.get(k) is v for k, v in allocation.HOLDS.items()),
            "lost native allocation hold")
    require(type(metadata["exchanges"]) is list
            and len(metadata["exchanges"]) == len(population["sa3_codes"]),
            "invalid native allocation exchanges")
    for area, exchange in zip(population["sa3_codes"], metadata["exchanges"], strict=True):
        area_rows = [row for row in rows if row["sa3_code"] == area]
        require(all(0 <= row["household_count"] < 2**64 for row in area_rows)
                and 0 < sum(row["household_count"] for row in area_rows) < 2**64,
                "native allocation counts exceed their u64 domain")
        require(type(exchange) is dict and exchange.keys() == {"sa3_code", "request", "response"}
                and exchange["sa3_code"] == area, "changed native allocation area")
        request, response = exchange["request"], exchange["response"]
        require(all(allocation.validator().is_valid(header) for header in (request, response)),
                "invalid native allocation manifest")
        require(request["direction"] == "request" and response["direction"] == "reply"
                and request["request_sha256"] == request["payload_sha256"] == response["request_sha256"]
                and request["protected"] is protected and response["protected"] is protected
                and request["rows"] == 3 + 3 * len(area_rows)
                and response["rows"] == 2 + len(area_rows)
                and response["payload_sha256"] == allocation.ipc.digest(
                    dict(counts=[str(row["household_count"]) for row in area_rows])),
                "changed native allocation output binding")
        expected = dict(allocation_provider_revision=allocation.REVISION,
                        allocation_provider_version=allocation.PROVIDER_VERSION,
                        allocation_policy=allocation.POLICY,
                        allocation_request_sha256=request["payload_sha256"],
                        allocation_response_sha256=response["payload_sha256"],
                        protected=protected, **allocation.HOLDS)
        require(all(all(type(row.get(k)) is type(v) and row.get(k) == v for k, v in expected.items())
                    and (protected or _geography_type(row) not in CARE_GEOGRAPHY_TYPES) for row in area_rows),
                "changed native household identity or hold")
    return dict(protected=protected, allocation_provider_revision=allocation.REVISION,
                allocation_provider_version=allocation.PROVIDER_VERSION,
                allocation_policy=allocation.POLICY,
                allocation_provenance_sha256=_digest(metadata), **allocation.HOLDS)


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

    Reported stages (the order does not imply a causal chain):
      wind_impact -> flood_inundation -> power_loss -> mnhp_battery_depletion ->
      tower_backhaul_loss -> road_severance -> retrieval_delay -> ed_surge

    The loop computes each weighted household row directly. It has no
    scheduled dispatches. Power loss, retrieval delays and ED presentations
    produce usage records. The scenario also produces a strategy matrix.

    All outputs carry epistemic_class = "modelled_scenario".
    """
    require(
        isinstance(population, dict)
        and population.get("synthetic") is True
        and population.get("epistemic_class") == "modelled_scenario",
        "population must be a modelled_scenario bundle from generate_fnq_population",
    )
    require(population.keys() <= _FRAME_KEYS, "unexpected population metadata")
    require(all(k not in population or population[k] == value
                for k, value in _POPULATION_SOURCE.items()), "inconsistent population source")
    require("seed" not in population or type(population["seed"]) is int, "invalid population seed")
    # The caller may reuse or change its own fitted frame after this run.
    population = deepcopy(population)
    households = population.get("households")
    require(
        isinstance(households, list) and len(households) > 0,
        "population must contain a non-empty households list",
    )

    areas = population.get("sa3_codes")
    require(isinstance(areas, list) and areas
            and all(type(a) is str and a and a == a.strip() for a in areas)
            and len(set(areas)) == len(areas), "invalid or duplicate area labels")
    totals = dict.fromkeys(areas, 0)
    seen = set()
    for row in households:
        require(isinstance(row, dict) and row.get("synthetic") is True
                and row.get("epistemic_class") == "modelled_scenario",
                "expected synthetic household row")
        _check_cell_labels(row)
        identifier = row.get("household_id")
        area = row.get("sa3_code")
        count = row.get("household_count")
        require(type(identifier) is str and identifier and identifier == identifier.strip()
                and identifier not in seen,
                "missing or duplicate household identifier")
        require(type(area) is str and area in totals, "undeclared area")
        require(type(count) is int and count >= 0, "invalid household count")
        seen.add(identifier)
        totals[area] += count
    require(all(totals.values()), "every area requires positive household support")
    total = population.get("total_synthetic_households")
    require(type(total) is int and total == sum(totals.values()), "household totals disagree")
    allocation_fields = _allocation_context(population)

    # Validate CARE strata: ILOC/IARE require a care_governance_receipt.
    care_count = sum(_geography_type(rec) in CARE_GEOGRAPHY_TYPES for rec in households)
    receipt_valid = validate_care_receipt(care_governance_receipt)
    care_hold = care_count > 0 and not receipt_valid
    public_promotion_hold = care_hold or bool(allocation_fields)

    require(type(seed) is int, "expected an integer scenario seed")
    population_id = _digest({"schema": SCHEMA_VERSION, "population": population})
    run_id = f"track19-jasper-{seed}-{population_id}"
    scheduler = DeterministicCascadeScheduler(seed=seed)
    stage_counts = dict.fromkeys(CASCADE_STAGES, 0)
    resource_events: list[dict[str, Any]] = []
    strategy_matrix: list[dict[str, Any]] = []
    active_rows = 0

    for hh in households:
        count = hh["household_count"]
        if count == 0:
            continue
        active_rows += 1
        agent_id = hh["household_id"]
        key = f"{seed}:{agent_id}"

        # Illustrative draws shared by all households represented by this row.
        # Duration uses a different key so occurrence does not truncate its range.
        power = _deterministic_bool(f"{key}:power", threshold=0.30)
        battery = power and _deterministic_bool(f"{key}:battery", threshold=0.55)
        road = _deterministic_bool(f"{key}:road", threshold=0.25)
        retrieval = road or power
        ed = retrieval and _deterministic_bool(f"{key}:ed", threshold=0.20)
        reached = {
            "wind_impact": _deterministic_bool(f"{key}:wind", threshold=0.18),
            "flood_inundation": _deterministic_bool(f"{key}:flood", threshold=0.12),
            "power_loss": power,
            "mnhp_battery_depletion": battery,
            "tower_backhaul_loss": _deterministic_bool(f"{key}:tower", threshold=0.40),
            "road_severance": road,
            "retrieval_delay": retrieval,
            "ed_surge": ed,
        }
        for stage, triggered in reached.items():
            if triggered:
                stage_counts[stage] += count

        def usage(prefix: str, kind: str, units: int, unit: str = "household_ticks") -> None:
            resource_events.append({
                "run_id": run_id,
                "knowledge_cutoff": JASPER_LANDFALL_UTC,
                "policy": {"rounding": {"scale": 2}},
                "usage_id": f"{prefix}-{agent_id}",
                "usage_type": kind,
                "household_id": agent_id,
                "household_count": count,
                "quantity": str(units * count),
                "unit": unit,
                "sa3_code": hh["sa3_code"],
                "geography_type": _geography_type(hh),
                "care_hold": care_hold,
                "epistemic_class": "modelled_scenario",
                "dapane_provider_revision": DAPANE_PINNED_REVISION,
                "standalone_mchs_dependency": None,
                **allocation_fields,
            })

        if power:
            duration = 1 + int(_deterministic_fraction(f"{key}:power:duration") * 72)
            usage("power", "residential_power_outage", duration)
            if battery:
                usage("mnhp-battery", "mnhp_battery_depletion", max(1, duration // 2))
        if retrieval:
            duration = 1 + int(_deterministic_fraction(f"{key}:retrieval") * 48)
            usage("retrieval", "aeromedical_retrieval_delay", duration)
        if ed:
            usage("ed", "emergency_department_presentation", 1, "presentation")

    # Build voiage-compatible strategy matrix: one row per SA3 x policy lever.
    policy_levers = (
        "mbsp_macro_towers",
        "mnhp_hardening",
        "uomo_leo_d2d",
        "remote_community_wifi",
        "digital_health_equity_supports",
    )
    for sa3, sa3_total in totals.items():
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
                    "care_hold": care_hold,
                    **allocation_fields,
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
        "populate_pinned_revision": allocation_fields.get("allocation_provider_revision", POPULATE_PINNED_REVISION),
        "populate_version": allocation_fields.get("allocation_provider_version", POPULATE_VERSION),
        "dapane_provider_revision": DAPANE_PINNED_REVISION,
        "voiage_provider_revision": VOIAGE_PINNED_REVISION,
        "seed": seed,
        "run_id": run_id,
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
        "agent_count": active_rows,
        "care_strata_count": care_count,
        "care_governance_receipt_supplied": receipt_valid,
        "public_promotion_hold": public_promotion_hold,
        "emails_sent": 0,
        "deterministic_replay_sha256": "",
        **_base_holds(),
        **allocation_fields,
    }


def _deterministic_bool(key: str, *, threshold: float) -> bool:
    """Deterministic boolean from SHA-256(key) in [0, 1)."""
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
    value = int(digest[:8], 16) / 2**32
    return value < threshold


def _deterministic_fraction(key: str) -> Fraction:
    """Deterministic Fraction in [0, 1) from SHA-256(key)."""
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
    value = int(digest[:8], 16)
    return Fraction(value, 2**32)


def _digest(value: dict[str, Any]) -> str:
    payload = json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _replay_digest(bundle: dict[str, Any]) -> str:
    return _digest({k: v for k, v in bundle.items() if k != "deterministic_replay_sha256"})


def finalize_bundle(bundle: dict[str, Any]) -> dict[str, Any]:
    """Bind the population, governance state and output rows in one replay."""
    bundle["deterministic_replay_sha256"] = _replay_digest(bundle)
    return bundle


def _check_area_export(bundle: dict[str, Any]) -> None:
    """These drafts support only an intact synthetic area scenario."""
    require(isinstance(bundle, dict) and bundle.get("schema_version") == SCHEMA_VERSION
            and bundle.get("deterministic_replay_sha256") == _replay_digest(bundle),
            "expected a finalised, unchanged scenario")
    require(bundle["public_promotion_hold"] is False and bundle["care_strata_count"] == 0
            and all(_geography_type(h) == "SA3" for h in bundle["population"]["households"]),
            "only the synthetic SA3 template supports area staging")
    require(bundle["publication_authorised"] is False and bundle["analytical_admission"] is False
            and bundle["synthetic_demonstration"] is True, "unexpected promotion or evidence class")

    # A new digest alone cannot validate quantities or strategy populations.
    # No CARE strata enter this adapter, so the receipt flag is informational.
    expected = build_cascade_twin(bundle["population"], seed=bundle["seed"])
    supplied = bundle["care_governance_receipt_supplied"]
    require(type(supplied) is bool, "expected a boolean receipt flag")
    expected["care_governance_receipt_supplied"] = supplied
    require(_replay_digest(expected) == bundle["deterministic_replay_sha256"],
            "area outputs do not replay from this population and seed")


def run_twin_pipeline(
    *,
    sa3_codes: tuple[str, ...] = FNQ_SA3_CODES,
    households_per_sa3: dict[str, int] | None = None,
    seed: int = 20231213,
    care_governance_receipt: dict[str, Any] | None = None,
    allocation_engine: Any = None,
    protected: bool = False,
) -> dict[str, Any]:
    """End-to-end: synthetic FNQ population -> Jasper cascade twin -> outputs."""
    population = generate_fnq_population(
        sa3_codes=sa3_codes,
        households_per_sa3=households_per_sa3,
        seed=seed,
        allocation_engine=allocation_engine,
        protected=protected,
    )
    bundle = build_cascade_twin(
        population,
        seed=seed,
        care_governance_receipt=care_governance_receipt,
    )
    return finalize_bundle(bundle)


# ---------------------------------------------------------------------------
# Synthetic usage staging for the Dapane adapter
# ---------------------------------------------------------------------------


def build_dapane_usage_ledger(bundle: dict[str, Any]) -> dict[str, Any]:
    """Stage unpriced household quantities without asserting a provider valuation."""
    _check_area_export(bundle)
    events = bundle["resource_events"]
    usage: list[dict[str, Any]] = []
    allocations: list[dict[str, Any]] = []

    for ev in events:
        usage.append(
            {
                "id": ev["usage_id"],
                "household_id": ev["household_id"],
                "household_count": ev["household_count"],
                "usage_type": ev["usage_type"],
                "quantity": ev["quantity"],
                "unit": ev["unit"],
                "sa3_code": ev["sa3_code"],
                "epistemic_class": ev["epistemic_class"],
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
        "run_id": bundle["run_id"],
        "replay_sha256": bundle["deterministic_replay_sha256"],
        "public_promotion_hold": bundle["public_promotion_hold"],
        "knowledge_cutoff": JASPER_LANDFALL_UTC,
        "policy": {"rounding": {"scale": 2}},
        "pricing_status": "unpriced",
        "quotes": [],
        "usage": usage,
        "allocations": allocations,
        "event_count": len(events),
        "dapane_provider_revision": DAPANE_PINNED_REVISION,
        "standalone_mchs_dependency": None,
        "epistemic_class": "modelled_scenario",
        **_base_holds(),
    }


# ---------------------------------------------------------------------------
# Synthetic strategy staging for the Voiage adapter
# ---------------------------------------------------------------------------


def build_voiage_strategy_table(bundle: dict[str, Any]) -> dict[str, Any]:
    """Keep one population per area and one score per area and lever."""
    _check_area_export(bundle)
    matrix = bundle["strategy_matrix"]
    populations = {row["sa3_code"]: row["affected_households"] for row in matrix}
    subgroups = [
        {
            "id": area,
            "label": f"Illustrative area {area}",
            "population": count,
            "geography_type": "SA3",
            "country_code": COUNTRY_CODE,
            "epistemic_class": "modelled_scenario",
        }
        for area, count in populations.items()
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
        "run_id": bundle["run_id"],
        "replay_sha256": bundle["deterministic_replay_sha256"],
        "public_promotion_hold": bundle["public_promotion_hold"],
        "strategy_names": list(dict.fromkeys(row["policy_lever"] for row in matrix)),
        "parameter_samples": [],
        "gate_definitions": [],
        "nb_3d": [],
        "perspectives": [],
        "voh_subgroups": subgroups,
        "voh_states": states,
        "dcea_strata": deepcopy(subgroups),
        "dcea_baseline_health": None,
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
    parser.add_argument("--populate-provider-root", type=Path)
    parser.add_argument("--populate-library", type=Path)
    parser.add_argument("--populate-qualification", type=Path)
    parser.add_argument("--populate-qualification-sha256")
    parser.add_argument("--protected", action="store_true",
                        help="retain an explicit protected marker on the selected native allocation")
    args = parser.parse_args(argv)

    try:
        out_path = _no_symlink_destination(args.output)
        sa3_codes = tuple(s.strip() for s in args.sa3_codes.split(","))
        selection = (args.populate_provider_root, args.populate_library,
                     args.populate_qualification, args.populate_qualification_sha256)
        require(not any(value is not None for value in selection)
                or all(value is not None for value in selection),
                "native Populate selection requires source, library, qualification and receipt digest")
        allocation_engine = None
        if all(value is not None for value in selection):
            from frontier import populate_exchange as allocation

            allocation_engine = allocation.load_native(*selection)

        bundle = run_twin_pipeline(
            sa3_codes=sa3_codes,
            households_per_sa3={s: args.households_per_sa3 for s in sa3_codes},
            seed=args.seed,
            allocation_engine=allocation_engine,
            protected=args.protected,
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

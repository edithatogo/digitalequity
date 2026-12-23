# SPDX-License-Identifier: Apache-2.0
"""Thin offline exact-decimal valuation adapter targeting dapane (TRACK-17-PR-1).

Supersedes the fictional Fraction arithmetic in ``tools/economic_support.py``
(left untouched because ``tools/`` is hash-pinned by Track 15 OpenGrep
declarations) with a ``dapane``-compatible exact-decimal microcosting,
conserving shared-cost allocation, interval rate-boundary segmentation, and
absorbed NWAU/IHACPA NEP26 funding-view boundary.

Standalone ``mchs`` NWAU calculators are deprecated and absorbed into
``dapane`` (``adapters/mchs_sources/``). This module introduces zero
standalone ``mchs`` dependency and never combines resource opportunity costs
with payer funding/budget transfers.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from collections.abc import Callable
from datetime import date
from decimal import ROUND_HALF_EVEN, Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "0.1"
DAPANE_PINNED_REVISION = "1be40cbb801e3ce589ea06f138e09b5736688f0b"
DAPANE_MCHS_PROFILE = "dapane-mchs-atlas/0.1"
DAPANE_INTERVAL_PROFILE = "dapane-interval/0.1"

COUNTRY_CODE = "AU"
CURRENCY = "AUD"
ALLOWED_COST_BASES = frozenset({"economic_cost", "financial_cost"})
ALLOWED_PERSPECTIVES = frozenset(
    {
        "provider",
        "healthcare_system",
        "health_focused_full_project",
        "public_sector_budget",
        "societal",
    }
)
ALLOWED_TIMINGS = frozenset({"start_of_year", "end_of_year"})
EXACT_DECIMAL_RE = re.compile(r"^(?:0|[1-9][0-9]{0,14})(?:\.[0-9]{1,12})?$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
HTTPS_URL_RE = re.compile(r"^https://[^\s]+$")

# IHACPA National Efficient Price 2026-27 public determination benchmark
IHACPA_NEP26_DEFAULT = {
    "determination_id": "ihacpa-nep-2026-27",
    "pricing_edition": "NEP-2026-27",
    "currency": "AUD",
    "price_year": 2026,
    "unit": "NWAU",
    "amount": "7418",
    "per_quantity": "1",
    "effective_from": "2026-07-01",
    "effective_to": "2027-07-01",
    "known_from": "2026-03-01",
    "source_url": "https://www.ihacpa.gov.au/",
    "epistemic_note": (
        "Average inpatient funding benchmark (2026-27 AUD/NWAU); distinct from "
        "local marginal resource opportunity cost."
    ),
}

DAPANE_ADAPTER_METADATA = {
    "provider": "dapane",
    "dapane_pinned_revision": DAPANE_PINNED_REVISION,
    "standalone_mchs_deprecated": True,
    "standalone_mchs_dependency": None,
    "geography_country": COUNTRY_CODE,
    "currency": CURRENCY,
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
    require(not isinstance(value, bool), "boolean rejected as exact quantity")
    require(
        not isinstance(value, float),
        "binary float rejected; pass exact string or Decimal",
    )
    if isinstance(value, Decimal):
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
            and re.fullmatch(r"[0-9]+", num) is not None
            and re.fullmatch(r"[1-9][0-9]*", den) is not None,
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


def parse_iso_date(value: Any) -> date:
    require(
        isinstance(value, str)
        and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) is not None,
        f"invalid ISO date: {value!r}",
    )
    return date.fromisoformat(value)


def round_fraction_half_even(value: Fraction, scale: int = 2) -> str:
    """Round an exact Fraction to a fixed decimal scale using half-even rounding."""
    require(
        type(scale) is int and 0 <= scale <= 8, "rounding scale must be integer in 0..8"
    )
    factor = 10**scale
    scaled = value * factor
    quotient, remainder = divmod(scaled.numerator, scaled.denominator)
    twice_rem = remainder * 2
    if twice_rem > scaled.denominator or (
        twice_rem == scaled.denominator and quotient % 2 == 1
    ):
        quotient += 1
    quant = Decimal(10) ** (-scale)
    dec = (Decimal(quotient) / Decimal(factor)).quantize(
        quant, rounding=ROUND_HALF_EVEN
    )
    return format(dec, "f")


def format_exact_fraction(value: Fraction) -> str:
    """Render an exact Fraction cleanly as decimal if terminating, else 'num/den'."""
    if value == 0:
        return "0"
    sign = "-" if value < 0 else ""
    num = abs(value.numerator)
    den = value.denominator
    p2 = 0
    while den % 2 == 0:
        den //= 2
        p2 += 1
    p5 = 0
    while den % 5 == 0:
        den //= 5
        p5 += 1
    if den == 1:
        scale = max(p2, p5)
        scaled_num = num * (5 ** (scale - p5)) * (2 ** (scale - p2))
        if scale == 0:
            return f"{sign}{scaled_num}"
        digits = str(scaled_num).rjust(scale + 1, "0")
        int_part = digits[:-scale]
        frac_part = digits[-scale:].rstrip("0")
        if not frac_part:
            return f"{sign}{int_part}"
        return f"{sign}{int_part}.{frac_part}"
    return f"{value.numerator}/{value.denominator}"


def _normalize_exact_json_value(value: Any, *, allow_zero: bool = True) -> Any:
    """Validate an exact quantity and convert Decimal inputs to exact JSON strings."""
    frac = parse_exact_fraction(value, allow_zero=allow_zero)
    if isinstance(value, Decimal):
        return format_exact_fraction(frac)
    if isinstance(value, dict):
        return {"numerator": value["numerator"], "denominator": value["denominator"]}
    return value


def _canonical_digest(payload: dict[str, Any]) -> str:
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def build_dapane_core_request(
    *,
    run_id: str,
    knowledge_cutoff: str,
    policy: dict[str, Any],
    quotes: list[dict[str, Any]],
    usage: list[dict[str, Any]],
    allocations: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Construct and validate a wire-compatible dapane core 0.1 request dictionary."""
    require(isinstance(run_id, str) and bool(run_id.strip()), "run_id required")
    cutoff = parse_iso_date(knowledge_cutoff)
    require(isinstance(policy, dict), "policy must be an object")
    require(policy.get("currency") == CURRENCY, "policy currency must be AUD")
    require(
        type(policy.get("price_year")) is int and 2000 <= policy["price_year"] <= 2100,
        "invalid price_year",
    )
    require(
        policy.get("perspective") in ALLOWED_PERSPECTIVES,
        "unsupported economic perspective",
    )
    require(policy.get("basis") in ALLOWED_COST_BASES, "unsupported cost basis")
    rounding = policy.get("rounding", {"scale": 2, "mode": "half_even"})
    require(
        isinstance(rounding, dict)
        and rounding.get("mode") == "half_even"
        and type(rounding.get("scale")) is int
        and 0 <= rounding["scale"] <= 8,
        "rounding must declare half_even mode and integer scale",
    )
    require(isinstance(quotes, list) and bool(quotes), "at least one quote required")
    require(isinstance(usage, list) and bool(usage), "at least one usage row required")

    normalized_quotes: list[dict[str, Any]] = []
    quote_ids: set[str] = set()
    for q in quotes:
        require(isinstance(q, dict), "quote must be an object")
        qid = q.get("id")
        require(
            isinstance(qid, str) and bool(qid.strip()) and qid not in quote_ids,
            "unique quote id required",
        )
        quote_ids.add(qid)
        require(
            q.get("currency") == policy["currency"], f"quote currency mismatch: {qid}"
        )
        require(
            q.get("price_year") == policy["price_year"],
            f"quote price_year mismatch: {qid}",
        )
        require(q.get("basis") == policy["basis"], f"quote basis mismatch: {qid}")
        norm_q = dict(q)
        norm_q["amount"] = _normalize_exact_json_value(q.get("amount"), allow_zero=True)
        norm_q["per_quantity"] = _normalize_exact_json_value(
            q.get("per_quantity", "1"), allow_zero=False
        )
        vf = parse_iso_date(q.get("valid_from"))
        vt = parse_iso_date(q.get("valid_to"))
        kf = parse_iso_date(q.get("known_from"))
        require(vf < vt, f"quote valid_from must precede valid_to: {qid}")
        require(kf <= cutoff, f"quote known_from exceeds knowledge_cutoff: {qid}")
        normalized_quotes.append(norm_q)

    normalized_usage: list[dict[str, Any]] = []
    use_ids: set[str] = set()
    for row in usage:
        require(isinstance(row, dict), "usage row must be an object")
        uid = row.get("id")
        require(
            isinstance(uid, str) and bool(uid.strip()) and uid not in use_ids,
            "unique usage id required",
        )
        use_ids.add(uid)
        require(row.get("quote_id") in quote_ids, f"unknown quote_id on usage {uid}")
        norm_row = dict(row)
        norm_row["quantity"] = _normalize_exact_json_value(
            row.get("quantity"), allow_zero=True
        )
        parse_iso_date(row.get("service_date"))
        normalized_usage.append(norm_row)

    req: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id,
        "knowledge_cutoff": knowledge_cutoff,
        "policy": {
            "id": str(policy.get("id", f"{run_id}-policy")),
            "version": str(policy.get("version", "1.0.0")),
            "currency": CURRENCY,
            "price_year": policy["price_year"],
            "perspective": policy["perspective"],
            "basis": policy["basis"],
            "rounding": {"scale": rounding["scale"], "mode": "half_even"},
        },
        "quotes": normalized_quotes,
        "usage": normalized_usage,
    }
    if allocations is not None:
        require(isinstance(allocations, list), "allocations must be a list")
        normalized_allocs: list[dict[str, Any]] = []
        for rule in allocations:
            require(isinstance(rule, dict), "allocation rule must be an object")
            shares = rule.get("shares")
            require(
                isinstance(shares, list) and bool(shares), "allocation shares required"
            )
            norm_shares: list[dict[str, Any]] = []
            for entry in shares:
                require(isinstance(entry, dict), "share entry must be an object")
                norm_entry = dict(entry)
                norm_entry["share"] = _normalize_exact_json_value(
                    entry.get("share"), allow_zero=False
                )
                norm_shares.append(norm_entry)
            norm_rule = dict(rule)
            norm_rule["shares"] = norm_shares
            normalized_allocs.append(norm_rule)
        req["allocations"] = normalized_allocs
    return req


def evaluate_conserving_ledger(
    request: dict[str, Any],
    *,
    evaluator: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Evaluate exact-decimal microcosting with conserving shared-cost allocation.

    Each resource line is charged once in the canonical source ledger. When an
    explicit allocation rule assigns shares of a shared asset (e.g. a regional
    macro tower or MNHP battery installation) across multiple SA3s or streams,
    the shares must sum strictly to 1 so zero cost is created or lost.

    If ``evaluator`` is supplied (for example, an installed ``dapane.evaluate``
    wheel or trusted native CLI bridge), the wire-compatible core request is
    dispatched to ``evaluator`` and cross-checked against exact conservation.
    """
    validated = build_dapane_core_request(
        run_id=request.get("run_id"),
        knowledge_cutoff=request.get("knowledge_cutoff"),
        policy=request.get("policy"),
        quotes=request.get("quotes"),
        usage=request.get("usage"),
        allocations=request.get("allocations"),
    )
    scale = validated["policy"]["rounding"]["scale"]
    quote_map = {q["id"]: q for q in validated["quotes"]}
    alloc_list = validated.get("allocations", [])

    # Validate allocations: every allocated usage_id must exist once and shares must sum to 1
    alloc_by_usage: dict[str, list[dict[str, Any]]] = {}
    for rule in alloc_list:
        require(isinstance(rule, dict), "allocation rule must be an object")
        usage_id = rule.get("usage_id")
        require(
            isinstance(usage_id, str) and usage_id not in alloc_by_usage,
            f"unique usage_id required per allocation rule: {usage_id!r}",
        )
        shares = rule.get("shares")
        require(
            isinstance(shares, list) and bool(shares),
            f"allocation shares required for {usage_id}",
        )
        seen_targets: set[str] = set()
        total_share = Fraction(0)
        parsed_shares: list[dict[str, Any]] = []
        for entry in shares:
            require(isinstance(entry, dict), "share entry must be an object")
            target = entry.get("target_id")
            require(
                isinstance(target, str)
                and bool(target.strip())
                and target not in seen_targets,
                f"unique target_id required in allocation for {usage_id}",
            )
            seen_targets.add(target)
            weight = parse_exact_fraction(entry.get("share"), allow_zero=False)
            total_share += weight
            parsed_shares.append({"target_id": target, "share": weight})
        require(
            total_share == Fraction(1),
            f"shared-cost allocation shares for {usage_id} must sum strictly to 1 (got {total_share})",
        )
        alloc_by_usage[usage_id] = parsed_shares

    usage_ids = {row["id"] for row in validated["usage"]}
    unknown_allocs = set(alloc_by_usage) - usage_ids
    require(
        not unknown_allocs,
        f"allocation references unknown usage_id: {sorted(unknown_allocs)}",
    )

    line_results: list[dict[str, Any]] = []
    object_exact: dict[str, Fraction] = {}
    total_exact = Fraction(0)

    for row in validated["usage"]:
        uid = row["id"]
        quote = quote_map[row["quote_id"]]
        require(
            row.get("target") == quote.get("target"), f"target mismatch on usage {uid}"
        )
        require(row.get("unit") == quote.get("unit"), f"unit mismatch on usage {uid}")
        sdate = parse_iso_date(row["service_date"])
        vfrom = parse_iso_date(quote["valid_from"])
        vto = parse_iso_date(quote["valid_to"])
        require(
            vfrom <= sdate < vto,
            f"service_date {sdate} outside half-open quote window [{vfrom}, {vto}) on {uid}",
        )
        qty = parse_exact_fraction(row["quantity"], allow_zero=True)
        rate = parse_exact_fraction(quote["amount"], allow_zero=True)
        per_qty = parse_exact_fraction(quote.get("per_quantity", "1"), allow_zero=False)
        line_exact = qty * rate / per_qty
        total_exact += line_exact

        allocated_entries: list[dict[str, Any]] = []
        if uid in alloc_by_usage:
            alloc_sum = Fraction(0)
            for item in alloc_by_usage[uid]:
                part = line_exact * item["share"]
                alloc_sum += part
                object_exact[item["target_id"]] = (
                    object_exact.get(item["target_id"], Fraction(0)) + part
                )
                allocated_entries.append(
                    {
                        "target_id": item["target_id"],
                        "share_exact": format_exact_fraction(item["share"]),
                        "amount_exact": format_exact_fraction(part),
                        "amount_rounded": round_fraction_half_even(part, scale),
                    }
                )
            require(alloc_sum == line_exact, f"conservation violated on {uid}")
        else:
            attr = row.get("attribution_object_id")
            require(
                isinstance(attr, str) and bool(attr.strip()),
                f"unallocated usage {uid} must declare attribution_object_id",
            )
            object_exact[attr] = object_exact.get(attr, Fraction(0)) + line_exact
            allocated_entries.append(
                {
                    "target_id": attr,
                    "share_exact": "1",
                    "amount_exact": format_exact_fraction(line_exact),
                    "amount_rounded": round_fraction_half_even(line_exact, scale),
                }
            )

        line_results.append(
            {
                "usage_id": uid,
                "quote_id": quote["id"],
                "target": row["target"],
                "unit": row["unit"],
                "service_date": row["service_date"],
                "quantity_exact": format_exact_fraction(qty),
                "amount_exact": format_exact_fraction(line_exact),
                "amount_rounded": round_fraction_half_even(line_exact, scale),
                "shared_asset_charged_once": True,
                "allocations": allocated_entries,
            }
        )

    allocated_total_exact = sum(object_exact.values(), Fraction(0))
    require(
        allocated_total_exact == total_exact, "ledger conservation invariant failed"
    )

    native_report: dict[str, Any] | None = None
    execution_mode = "offline_exact_decimal_mirror"
    if evaluator is not None:
        native_report = evaluator(validated)
        require(
            isinstance(native_report, dict),
            "native dapane evaluator must return an object",
        )
        native_rounded = native_report.get("totals", {}).get("rounded")
        expected_rounded = round_fraction_half_even(total_exact, scale)
        require(
            native_rounded == expected_rounded,
            f"native dapane total {native_rounded!r} disagreed with exact conservation {expected_rounded!r}",
        )
        execution_mode = "native_dapane_verified"

    return {
        "schema_version": SCHEMA_VERSION,
        "run_id": validated["run_id"],
        "knowledge_cutoff": validated["knowledge_cutoff"],
        "execution_mode": execution_mode,
        "policy": validated["policy"],
        "request_sha256": _canonical_digest(validated),
        "lines": line_results,
        "totals": {
            "exact": format_exact_fraction(total_exact),
            "rounded": round_fraction_half_even(total_exact, scale),
            "currency": CURRENCY,
            "basis": validated["policy"]["basis"],
        },
        "object_views": {
            obj_id: {
                "exact": format_exact_fraction(amount),
                "rounded": round_fraction_half_even(amount, scale),
            }
            for obj_id, amount in sorted(object_exact.items())
        },
        "conservation": {
            "source_total_exact": format_exact_fraction(total_exact),
            "allocated_total_exact": format_exact_fraction(allocated_total_exact),
            "exact_residual": "0",
            "conserved": True,
            "double_counting_prevented": True,
        },
        "native_report": native_report,
        **DAPANE_ADAPTER_METADATA,
    }


def _native_interval_view(
    envelope: dict[str, Any],
    normalized_quotes: list[dict[str, Any]],
    scale: int,
    *,
    provider_root: Path | None,
    provider_binary_sha256: str | None,
) -> dict[str, Any]:
    """Translate native intervals, retaining the legacy interval-only view."""
    base = envelope["request"]
    intervals = envelope["intervals"]
    require(not any(base.get(key) for key in (
        "usage", "allocations", "capacity_allocations", "objects",
        "processes", "events", "object_relations",
    )), "native compatibility view requires interval-only valuation without allocations")
    require(all(isinstance(iv, dict) for iv in intervals), "interval objects required")
    request = {
        **envelope, "request": {**base, "quotes": normalized_quotes},
        "intervals": [{**iv, "quantity": _normalize_exact_json_value(iv.get("quantity"))}
                      for iv in intervals],
    }
    native = _native_dapane_json(
        "evaluate-intervals", request, provider_root=provider_root,
        provider_binary_sha256=provider_binary_sha256,
    )
    report = native["report"]
    require(native["schema_version"] == SCHEMA_VERSION
            and native["method_version"] == "dapane-intervals-v0.1.0"
            and report["run_id"] == base["run_id"] and report["policy"] == base["policy"],
            "native interval report context mismatch")
    lines = {row["id"]: row for row in report["lines"]}
    ids = {iv["id"] for iv in intervals}
    require(len(ids) == len(intervals) and len(lines) == len(report["lines"]) == len(native["segments"])
            and {seg["interval_id"] for seg in native["segments"]} == ids,
            "native interval inventory mismatch")
    used, segments, usage = set(), [], []
    total, rounded_sum = Fraction(0), Decimal(0)
    # Provider order is canonical; retain the consumer's original interval order.
    for iv in intervals:
        start, end = parse_iso_date(iv["start"]), parse_iso_date(iv["end"])
        quantity = parse_exact_fraction(iv["quantity"])
        cursor = start
        observed = Fraction(0)
        rows = sorted((seg for seg in native["segments"] if seg["interval_id"] == iv["id"]),
                      key=lambda seg: seg["start"])
        for index, seg in enumerate(rows, 1):
            first, last = parse_iso_date(seg["start"]), parse_iso_date(seg["end"])
            line = lines[seg["line_id"]]
            qty = parse_exact_fraction(seg["quantity"])
            exact = parse_exact_fraction(line["exact"])
            days = (last - first).days
            require(start < end and cursor == first < last <= end
                    and seg["line_id"] not in used and seg["quote_id"] in iv["quote_ids"]
                    and line["quote_id"] == seg["quote_id"]
                    and line["target"] == iv["target"] and line["unit"] == iv["unit"]
                    and line["service_date"] == seg["start"]
                    and parse_exact_fraction(line["quantity"]) == qty,
                    "native interval line context mismatch")
            weight = Fraction(days, (end - start).days)
            require(qty == quantity * weight and line["rounded"] == round_fraction_half_even(exact, scale),
                    "native interval quantity or rounding mismatch")
            used.add(seg["line_id"])
            cursor, observed = last, observed + qty
            total += exact
            rounded_sum += Decimal(line["rounded"])
            seg_id = f"{iv['id']}:seg-{index}"
            segments.append({
                "segment_id": seg_id, "interval_id": iv["id"], "quote_id": seg["quote_id"],
                "start": seg["start"], "end": seg["end"], "days": days,
                "day_weight_exact": format_exact_fraction(weight),
                "quantity_exact": format_exact_fraction(qty),
                "amount_exact": format_exact_fraction(exact), "amount_rounded": line["rounded"],
            })
            usage.append({
                "id": seg_id, "target": iv["target"], "unit": iv["unit"],
                "quantity": {"numerator": str(qty.numerator), "denominator": str(qty.denominator)},
                "service_date": seg["start"], "quote_id": seg["quote_id"],
                "attribution_object_id": iv.get("attribution_object_id", iv["id"]),
            })
        require(cursor == end and observed == quantity, "native interval coverage mismatch")
    require(used == set(lines) and parse_exact_fraction(report["totals"]["exact"]) == total
            and Decimal(report["totals"]["rounded"]) == rounded_sum, "native interval total mismatch")
    return {
        "profile": DAPANE_INTERVAL_PROFILE, "run_id": base["run_id"], "segments": segments,
        "totals": {"exact": format_exact_fraction(total),
                   "rounded_from_exact": round_fraction_half_even(total, scale),
                   "sum_of_rounded_segments": format(rounded_sum, f".{scale}f"), "currency": CURRENCY},
        "replay_scalar_request": {
            "schema_version": SCHEMA_VERSION, "run_id": base["run_id"],
            "knowledge_cutoff": base["knowledge_cutoff"], "policy": base["policy"],
            "quotes": normalized_quotes, "usage": usage,
        },
        "valuation_execution": _valuation_execution(native, provider_binary_sha256),
        **DAPANE_ADAPTER_METADATA,
    }


def evaluate_interval_schedule(
    interval_request: dict[str, Any],
    *,
    provider_root: Path | None = None,
    provider_binary_sha256: str | None = None,
) -> dict[str, Any]:
    """Split uniform calendar-day intervals across half-open quote rate boundaries.

    Mirrors ``dapane`` interval profile 0.1 (e.g. ``fixtures/intervals/rate-boundary.json``):
    exact rational day weights ``segment_days / total_days`` and ``ROUND_HALF_EVEN``
    per generated segment. Refuses gaps, overlapping quotes, or reversed bounds.
    """
    require(isinstance(interval_request, dict), "interval request must be an object")
    require(
        interval_request.get("schema_version") == SCHEMA_VERSION,
        "unsupported interval schema_version",
    )
    base = interval_request.get("request")
    intervals = interval_request.get("intervals")
    require(isinstance(base, dict), "interval request must include base request object")
    require(
        isinstance(intervals, list) and bool(intervals),
        "at least one interval required",
    )

    cutoff = parse_iso_date(base.get("knowledge_cutoff"))
    policy = base.get("policy")
    require(
        isinstance(policy, dict) and policy.get("currency") == CURRENCY,
        "AUD policy required",
    )
    require(
        type(policy.get("price_year")) is int and 2000 <= policy["price_year"] <= 2100,
        "invalid policy price_year",
    )
    require(
        policy.get("perspective") in ALLOWED_PERSPECTIVES,
        "unsupported economic perspective",
    )
    require(policy.get("basis") in ALLOWED_COST_BASES, "unsupported cost basis")
    scale = policy.get("rounding", {}).get("scale", 2)
    require(type(scale) is int and 0 <= scale <= 8, "invalid rounding scale")
    quotes = base.get("quotes")
    require(isinstance(quotes, list) and bool(quotes), "quotes required")
    normalized_quotes: list[dict[str, Any]] = []
    quote_map: dict[str, dict[str, Any]] = {}
    for q in quotes:
        require(isinstance(q, dict), "quote must be an object")
        qid = q.get("id")
        require(
            isinstance(qid, str) and bool(qid.strip()) and qid not in quote_map,
            "unique quote id required",
        )
        norm_q = dict(q)
        norm_q["amount"] = _normalize_exact_json_value(q.get("amount"), allow_zero=True)
        norm_q["per_quantity"] = _normalize_exact_json_value(
            q.get("per_quantity", "1"), allow_zero=False
        )
        normalized_quotes.append(norm_q)
        quote_map[qid] = norm_q

    if provider_root is not None or provider_binary_sha256 is not None:
        return _native_interval_view(
            interval_request, normalized_quotes, scale, provider_root=provider_root,
            provider_binary_sha256=provider_binary_sha256,
        )

    segments_out: list[dict[str, Any]] = []
    replay_usage: list[dict[str, Any]] = []
    grand_exact = Fraction(0)
    grand_rounded_sum = Decimal(0)

    for iv in intervals:
        require(isinstance(iv, dict), "interval entry must be an object")
        require(
            iv.get("exposure") == "uniform_calendar_day",
            "only explicit uniform_calendar_day exposure is supported",
        )
        iv_id = iv.get("id")
        require(isinstance(iv_id, str) and bool(iv_id.strip()), "interval id required")
        start = parse_iso_date(iv.get("start"))
        end = parse_iso_date(iv.get("end"))
        require(start < end, f"interval start must precede end: {iv_id}")
        total_days = (end - start).days
        qty = parse_exact_fraction(iv.get("quantity"), allow_zero=True)
        qids = iv.get("quote_ids")
        require(
            isinstance(qids, list) and bool(qids),
            f"quote_ids required on interval {iv_id}",
        )

        selected_quotes = []
        for qid in qids:
            require(qid in quote_map, f"unknown quote_id {qid!r} in interval {iv_id}")
            q = quote_map[qid]
            require(
                q.get("currency") == policy["currency"],
                f"quote currency mismatch for {qid}",
            )
            require(
                q.get("price_year") == policy["price_year"],
                f"quote price_year mismatch for {qid}",
            )
            require(
                q.get("basis") == policy["basis"],
                f"quote basis mismatch for {qid}",
            )
            require(q.get("target") == iv.get("target"), f"target mismatch for {qid}")
            require(q.get("unit") == iv.get("unit"), f"unit mismatch for {qid}")
            vf = parse_iso_date(q["valid_from"])
            vt = parse_iso_date(q["valid_to"])
            kf = parse_iso_date(q["known_from"])
            require(vf < vt and kf <= cutoff, f"invalid quote dates on {qid}")
            selected_quotes.append((vf, vt, q))

        selected_quotes.sort(key=lambda item: (item[0], item[1]))
        # Check for overlaps among selected quotes
        for idx in range(len(selected_quotes) - 1):
            require(
                selected_quotes[idx][1] <= selected_quotes[idx + 1][0],
                f"overlapping quote windows in interval {iv_id}",
            )

        cursor = start
        covered_days = 0
        seg_index = 0
        for vf, vt, q in selected_quotes:
            seg_start = max(start, vf)
            seg_end = min(end, vt)
            if seg_start >= seg_end:
                continue
            require(
                seg_start == cursor,
                f"uncovered rate-boundary gap between {cursor} and {seg_start} on {iv_id}",
            )
            seg_days = (seg_end - seg_start).days
            cursor = seg_end
            covered_days += seg_days
            seg_index += 1

            weight = Fraction(seg_days, total_days)
            seg_qty = qty * weight
            rate = parse_exact_fraction(q["amount"], allow_zero=True)
            per_qty = parse_exact_fraction(q.get("per_quantity", "1"), allow_zero=False)
            seg_exact = seg_qty * rate / per_qty
            seg_rounded = round_fraction_half_even(seg_exact, scale)
            grand_exact += seg_exact
            grand_rounded_sum += Decimal(seg_rounded)

            seg_id = f"{iv_id}:seg-{seg_index}"
            segments_out.append(
                {
                    "segment_id": seg_id,
                    "interval_id": iv_id,
                    "quote_id": q["id"],
                    "start": seg_start.isoformat(),
                    "end": seg_end.isoformat(),
                    "days": seg_days,
                    "day_weight_exact": format_exact_fraction(weight),
                    "quantity_exact": format_exact_fraction(seg_qty),
                    "amount_exact": format_exact_fraction(seg_exact),
                    "amount_rounded": seg_rounded,
                }
            )
            replay_usage.append(
                {
                    "id": seg_id,
                    "target": iv["target"],
                    "unit": iv["unit"],
                    "quantity": {
                        "numerator": str(seg_qty.numerator),
                        "denominator": str(seg_qty.denominator),
                    },
                    "service_date": seg_start.isoformat(),
                    "quote_id": q["id"],
                    "attribution_object_id": iv.get("attribution_object_id", iv_id),
                }
            )

        require(
            cursor == end and covered_days == total_days,
            f"interval {iv_id} not completely covered by quotes (stopped at {cursor}, expected {end})",
        )

    quant = Decimal(10) ** (-scale)
    return {
        "profile": DAPANE_INTERVAL_PROFILE,
        "run_id": base.get("run_id"),
        "segments": segments_out,
        "totals": {
            "exact": format_exact_fraction(grand_exact),
            "rounded_from_exact": round_fraction_half_even(grand_exact, scale),
            "sum_of_rounded_segments": format(
                grand_rounded_sum.quantize(quant, rounding=ROUND_HALF_EVEN), "f"
            ),
            "currency": CURRENCY,
        },
        "replay_scalar_request": {
            "schema_version": SCHEMA_VERSION,
            "run_id": base.get("run_id"),
            "knowledge_cutoff": base.get("knowledge_cutoff"),
            "policy": policy,
            "quotes": normalized_quotes,
            "usage": replay_usage,
        },
        **DAPANE_ADAPTER_METADATA,
    }


def _native_nwau_report(
    activities: list[dict[str, Any]], quote: dict[str, Any],
    *,
    knowledge_cutoff: str | None,
    provider_root: Path | None,
    provider_binary_sha256: str | None,
) -> dict[str, Any]:
    """Build the existing native funding contract from caller-supplied provenance."""
    cutoff = parse_iso_date(knowledge_cutoff)
    require(parse_iso_date(quote.get("known_from")) <= cutoff,
            "NEP quote not known by the requested cutoff")
    require(type(quote.get("price_year")) is int, "NEP quote price year required")

    def source(value):
        require(isinstance(value, dict) and value.get("access") == "public",
                "explicit public source provenance required for native funding")
        return value

    quote_id, target = "nep26-nwau", "supplied-nwau-activity"
    usage = []
    for act in activities:
        require(isinstance(act, dict), "activity entry must be an object")
        aid = act.get("id")
        require(isinstance(aid, str) and bool(aid.strip()), "activity id required")
        usage.append({
            "id": aid, "use_id": aid, "kind": "activity_measure", "target": target,
            "unit": "NWAU", "quantity": _normalize_exact_json_value(act.get("nwau")),
            "service_date": parse_iso_date(act.get("service_date")).isoformat(),
            "quote_id": quote_id, "source": source(act.get("source")),
        })
    request = {
        "schema_version": SCHEMA_VERSION, "run_id": "au-nep26-funding-view",
        "knowledge_cutoff": knowledge_cutoff,
        "policy": {"id": "au-nep26-funding", "version": "1", "currency": CURRENCY,
                   "price_year": quote["price_year"], "perspective": "payer", "basis": "funding",
                   "rounding": {"scale": 2, "mode": "half_even"}},
        "quotes": [{
            "id": quote_id, "kind": "activity_measure", "target": target, "unit": "NWAU",
            "amount": _normalize_exact_json_value(quote["amount"], allow_zero=False),
            "per_quantity": _normalize_exact_json_value(quote.get("per_quantity", "1"), allow_zero=False),
            "currency": CURRENCY, "price_year": quote["price_year"], "basis": "funding",
            "components": ["activity_funding"], "valid_from": quote["effective_from"],
            "valid_to": quote["effective_to"], "known_from": quote["known_from"],
            "source": source(quote.get("source")),
        }],
        "usage": usage,
    }
    report = _native_dapane_json(
        "evaluate", request, provider_root=provider_root,
        provider_binary_sha256=provider_binary_sha256,
    )
    require(report["schema_version"] == SCHEMA_VERSION and report["run_id"] == request["run_id"]
            and report["policy"] == request["policy"]
            and len(report["lines"]) == len(usage), "native funding report context mismatch")
    return report


def evaluate_nwau_funding_view(
    *,
    activities: list[dict[str, Any]],
    nep_quote: dict[str, Any] | None = None,
    resource_cost_report: dict[str, Any] | None = None,
    epistemic_class: str = "modelled_scenario",
    provider_root: Path | None = None,
    provider_binary_sha256: str | None = None,
    knowledge_cutoff: str | None = None,
) -> dict[str, Any]:
    """Value exact NWAU activity measures under IHACPA NEP pricing via dapane pattern.

    Strictly separates payer activity funding (NWAU x NEP) from economic
    resource opportunity cost: no combined total is ever emitted, standalone
    ``mchs`` is deprecated and unused, and binary floats are rejected.
    """
    require(
        epistemic_class in {"modelled_scenario", "derived_descriptive"},
        "invalid epistemic_class for NWAU valuation",
    )
    require(
        isinstance(activities, list) and bool(activities),
        "at least one NWAU activity required",
    )
    quote = dict(IHACPA_NEP26_DEFAULT) if nep_quote is None else dict(nep_quote)
    require(quote.get("currency") == CURRENCY, "NEP quote currency must be AUD")
    require(quote.get("unit") == "NWAU", "NEP quote unit must be NWAU")
    nep_rate = parse_exact_fraction(quote.get("amount"), allow_zero=False)
    per_qty = parse_exact_fraction(quote.get("per_quantity", "1"), allow_zero=False)
    vfrom = parse_iso_date(quote.get("effective_from"))
    vto = parse_iso_date(quote.get("effective_to"))
    require(vfrom < vto, "NEP quote effective_from must precede effective_to")

    native = None
    native_lines = {}
    if provider_root is not None or provider_binary_sha256 is not None or knowledge_cutoff is not None:
        native = _native_nwau_report(
            activities, quote, knowledge_cutoff=knowledge_cutoff, provider_root=provider_root,
            provider_binary_sha256=provider_binary_sha256,
        )
        native_lines = {line["id"]: line for line in native["lines"]}
        require(len(native_lines) == len(activities), "native funding line inventory mismatch")

    activity_rows: list[dict[str, Any]] = []
    total_nwau = Fraction(0)
    total_funding = Fraction(0)
    seen_ids: set[str] = set()

    for act in activities:
        require(isinstance(act, dict), "activity entry must be an object")
        aid = act.get("id")
        require(
            isinstance(aid, str) and bool(aid.strip()) and aid not in seen_ids,
            "unique activity id required",
        )
        seen_ids.add(aid)
        sdate = parse_iso_date(act.get("service_date"))
        require(
            vfrom <= sdate < vto,
            f"activity {aid} service_date {sdate} outside NEP window [{vfrom}, {vto})",
        )
        nwau = parse_exact_fraction(act.get("nwau"), allow_zero=True)
        if native is None:
            funding = nwau * nep_rate / per_qty
        else:
            require(aid in native_lines, "native funding activity missing")
            line = native_lines[aid]
            funding = parse_exact_fraction(line["exact"])
            require(line["kind"] == "activity_measure" and line["unit"] == "NWAU"
                    and line["quote_id"] == "nep26-nwau"
                    and line["service_date"] == sdate.isoformat()
                    and parse_exact_fraction(line["quantity"]) == nwau
                    and line["rounded"] == round_fraction_half_even(funding, 2),
                    "native funding line context mismatch")
        total_nwau += nwau
        total_funding += funding
        activity_rows.append(
            {
                "id": aid,
                "classification_code": str(
                    act.get("classification_code", "UNSPECIFIED")
                ),
                "service_date": sdate.isoformat(),
                "nwau_exact": format_exact_fraction(nwau),
                "funding_exact_aud": format_exact_fraction(funding),
                "funding_rounded_aud": round_fraction_half_even(funding, 2),
            }
        )

    if native is not None:
        require(set(native_lines) == seen_ids
                and parse_exact_fraction(native["totals"]["exact"]) == total_funding,
                "native funding total mismatch")

    views: dict[str, Any] = {
        "funding": {
            "view_type": "activity_funding_transfer",
            "pricing_edition": quote.get("pricing_edition", "NEP-2026-27"),
            "nep_rate_aud_per_nwau": format_exact_fraction(nep_rate / per_qty),
            "total_nwau_exact": format_exact_fraction(total_nwau),
            "total_funding_exact_aud": format_exact_fraction(total_funding),
            "total_funding_rounded_aud": round_fraction_half_even(total_funding, 2),
            "activities": activity_rows,
        }
    }
    if resource_cost_report is not None:
        require(
            isinstance(resource_cost_report, dict) and "totals" in resource_cost_report,
            "invalid resource_cost_report",
        )
        basis = resource_cost_report["totals"].get("basis")
        require(
            basis in ALLOWED_COST_BASES,
            f"resource_cost_report must declare basis in {sorted(ALLOWED_COST_BASES)}",
        )
        view_type = (
            "economic_resource_opportunity_cost"
            if basis == "economic_cost"
            else "financial_expenditure_cost"
        )
        views["resource_cost"] = {
            "view_type": view_type,
            "basis": basis,
            "total_exact_aud": resource_cost_report["totals"]["exact"],
            "total_rounded_aud": resource_cost_report["totals"]["rounded"],
        }

    return {
        "profile": DAPANE_MCHS_PROFILE,
        "epistemic_class": epistemic_class,
        "views": views,
        **({"valuation_execution": _valuation_execution(native, provider_binary_sha256)}
           if native is not None else {}),
        "opportunity_cost_combined_with_funding": False,
        "combined_total_omitted": True,
        "causal_effect": None,
        "qaly_gain": None,
        "icer": None,
        **DAPANE_ADAPTER_METADATA,
    }


def _native_dapane_json(
    command: str,
    request: dict[str, Any],
    *,
    provider_root: Path | None,
    provider_binary_sha256: str | None,
) -> dict[str, Any]:
    """Use the explicitly provisioned, digest-bound CLI; never fall back."""
    require(command in {"evaluate-discount", "evaluate-intervals", "evaluate"},
            "unsupported native valuation operation")
    require(isinstance(provider_root, Path) and isinstance(provider_binary_sha256, str),
            "native valuation requires checkout and qualified binary digest")
    root = provider_root.resolve()
    binary = root / "target/debug/dapane"
    require(SHA256_RE.fullmatch(provider_binary_sha256) is not None,
            "expected qualified Dapane binary SHA-256")
    revision = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        capture_output=True, text=True, timeout=20, check=False,
    )
    require(revision.returncode == 0 and revision.stdout.strip() == DAPANE_PINNED_REVISION,
            "Dapane checkout does not match pinned revision")
    require(binary.is_file() and hashlib.sha256(binary.read_bytes()).hexdigest() == provider_binary_sha256,
            "Dapane binary does not match qualified digest")
    execution = subprocess.run(
        [str(binary), command, "-"],
        input=json.dumps(request, allow_nan=False).encode("utf-8"),
        capture_output=True, timeout=20, check=False,
    )
    require(execution.returncode == 0, "native Dapane refused valuation request")
    report = parse_strict_json(execution.stdout)
    require(isinstance(report, dict), "native Dapane report must be an object")
    return report


def _valuation_execution(report: dict[str, Any], binary_sha256: str) -> dict[str, Any]:
    require(all(isinstance(report.get(key), str) and bool(report[key])
                for key in ("input_digest", "output_digest")), "native valuation digests required")
    return {"mode": "native_dapane_cli", "provider_revision": DAPANE_PINNED_REVISION,
            "provider_binary_sha256": binary_sha256, "input_digest": report["input_digest"],
            "output_digest": report["output_digest"]}


def _native_discount_report(
    annual_amounts: list[str | Decimal],
    *,
    real_rate: str | Decimal,
    timing: str,
    scale: int,
    provider_root: Path,
    provider_binary_sha256: str,
) -> dict[str, Any]:
    """Map the qualified native discount report to the retained public shape."""
    request = {
        "schema_version": SCHEMA_VERSION, "basis": "real",
        "real_rate": _normalize_exact_json_value(real_rate),
        "timing": timing, "scale": scale,
        "annual_amounts": [_normalize_exact_json_value(value) for value in annual_amounts],
    }
    native = _native_dapane_json(
        "evaluate-discount", request, provider_root=provider_root,
        provider_binary_sha256=provider_binary_sha256,
    )
    rate = parse_exact_fraction(real_rate)
    require(
        native["schema_version"] == SCHEMA_VERSION
        and native["method_version"] == "dapane-discount-v0.1.0"
        and native["basis"] == "real"
        and native["timing"] == timing
        and native["scale"] == scale
        and parse_exact_fraction(native["real_rate"]) == rate
        and native["horizon_years"] == len(annual_amounts)
        and len(native["periods"]) == len(annual_amounts),
        "native Dapane discount report context mismatch",
    )
    periods = []
    total = parse_exact_fraction(native["present_value_exact"])
    observed_total = Fraction(0)
    for idx, (amount, row) in enumerate(zip(annual_amounts, native["periods"], strict=True)):
        undiscounted = parse_exact_fraction(row["undiscounted_exact"])
        pv = parse_exact_fraction(row["present_value_exact"])
        require(
            row["year_index"] == idx
            and row["exponent"] == idx + (timing == "end_of_year")
            and undiscounted == parse_exact_fraction(amount)
            and row["present_value_rounded"] == round_fraction_half_even(pv, scale),
            "native Dapane period report mismatch",
        )
        observed_total += pv
        periods.append({
            "year_index": row["year_index"], "exponent": row["exponent"],
            "undiscounted_exact": format_exact_fraction(undiscounted),
            "present_value_exact": format_exact_fraction(pv),
            "present_value_rounded": row["present_value_rounded"],
        })
    require(
        observed_total == total
        and native["present_value_rounded"] == round_fraction_half_even(total, scale),
        "native Dapane discount total mismatch",
    )
    return {
        "basis": "real", "real_rate": format_exact_fraction(rate), "timing": timing,
        "horizon_years": len(annual_amounts),
        "present_value_exact": format_exact_fraction(total),
        "present_value_rational": {
            "numerator": str(total.numerator), "denominator": str(total.denominator),
        },
        "present_value_rounded": native["present_value_rounded"], "periods": periods,
    }


def discount_cash_flows(
    annual_amounts: list[str | Decimal],
    *,
    real_rate: str | Decimal,
    basis: str = "real",
    timing: str = "start_of_year",
    scale: int = 2,
    provider_root: Path | None = None,
    provider_binary_sha256: str | None = None,
) -> dict[str, Any]:
    """Discount real cash flows via an explicit native provider or the retained reference."""
    require(
        basis == "real", "real discount rate cannot be applied to nominal cash flows"
    )
    require(timing in ALLOWED_TIMINGS, f"unsupported within-period timing: {timing}")
    require(
        isinstance(annual_amounts, list) and bool(annual_amounts),
        "annual_amounts required",
    )
    rate = parse_exact_fraction(real_rate, allow_zero=True)
    require(rate <= Fraction(1, 2), "real discount rate exceeds plausible 50% bound")
    if provider_root is not None or provider_binary_sha256 is not None:
        if provider_root is None or provider_binary_sha256 is None:
            raise ValueError("native discounting requires checkout and qualified binary digest")
        require(type(scale) is int and 0 <= scale <= 8, "rounding scale must be integer in 0..8")
        return _native_discount_report(
            annual_amounts, real_rate=real_rate, timing=timing, scale=scale,
            provider_root=provider_root, provider_binary_sha256=provider_binary_sha256,
        )

    pv_exact = Fraction(0)
    per_period: list[dict[str, Any]] = []
    for idx, raw_amount in enumerate(annual_amounts):
        amt = parse_exact_fraction(raw_amount, allow_zero=True)
        exponent = idx if timing == "start_of_year" else idx + 1
        factor = (Fraction(1) + rate) ** exponent
        pv = amt / factor
        pv_exact += pv
        per_period.append(
            {
                "year_index": idx,
                "exponent": exponent,
                "undiscounted_exact": format_exact_fraction(amt),
                "present_value_exact": format_exact_fraction(pv),
                "present_value_rounded": round_fraction_half_even(pv, scale),
            }
        )

    return {
        "basis": basis,
        "real_rate": format_exact_fraction(rate),
        "timing": timing,
        "horizon_years": len(annual_amounts),
        "present_value_exact": format_exact_fraction(pv_exact),
        "present_value_rational": {
            "numerator": str(pv_exact.numerator),
            "denominator": str(pv_exact.denominator),
        },
        "present_value_rounded": round_fraction_half_even(pv_exact, scale),
        "periods": per_period,
    }

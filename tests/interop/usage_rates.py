# SPDX-License-Identifier: Apache-2.0
"""One synthetic Dapane check per resource. No pooled or empirical valuation."""

from collections import Counter
from fractions import Fraction
import hashlib
import json

PIN = "1be40cbb801e3ce589ea06f138e09b5736688f0b"
STREAMS = {
    1: "37220d5d1d258903ad291517dac7020c19f3f86fd33d8d36979298a8fc09d204",
    42: "a95465f9853fed71634f69f02872931086010a1946b50c08f668389dee06c3f4",
    20231213: "099f949943db607af9048d2c88cd897985e8eea27350a77ba5ad3f041e0ef560",
    20241028: "2e3df70dcb0dea9a70555da1f83829620d899759e19b4baad3bb87e51e1573c5",
}
CENTS = {
    "3": ("residential_power_outage", 7),
    "4": ("mnhp_battery_depletion", 11),
    "7": ("aeromedical_retrieval_delay", 13),
    "8": ("emergency_department_presentation", 17),
}


def fingerprint(rows):
    data = json.dumps(rows, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(data).hexdigest()


def prepare(seed, rows):
    if (type(seed) is not int or type(rows) is not list or seed not in STREAMS
            or fingerprint(rows) != STREAMS[seed]):
        raise ValueError("unrecognised synthetic usage stream")
    quantities = Counter()
    for row in rows:
        stage = row["payload_ref"].split("-")[-1]
        quantities[stage, row["unit"]] += row["quantity"]
    requests = []
    source = dict(id="illustrative-scaling", version="1", evidence="synthetic",
                  access="public", validation="unvalidated")
    for stage, (target, rate) in CENTS.items():
        unit = "presentation" if stage == "8" else "household_ticks"
        count = quantities.pop((stage, unit))
        base = dict(kind="resource_use", target=target, unit=unit, source=source)
        quote = dict(**base, id="example", amount=f"0.{rate:02d}", per_quantity="1", currency="AUD",
                     price_year=2026, basis="economic_cost", valid_from="2026-01-01",
                     valid_to="2027-01-01", known_from="2026-01-01", components=[target])
        usage = dict(**base, id="aggregate", use_id="aggregate", quantity=str(count), quote_id="example",
                     service_date="2026-01-01", attribution_object_id="synthetic")
        requests.append(dict(
            run_id=f"synthetic-{seed}-stage-{stage}", knowledge_cutoff="2026-01-01",
            policy=dict(id="test-only", version="1.0.0", currency="AUD", price_year=2026,
                        perspective="health_focused_full_project", basis="economic_cost",
                        rounding=dict(scale=2, mode="half_even")),
            quotes=[quote], usage=[usage], allocations=[],
        ))
    if quantities:
        raise ValueError("unexpected quantity")
    return requests

def check_native(seed, rows):
    """Price one aggregate per call. Do not combine overlapping durations."""
    from frontier import dapane_adapter as dapane

    answer = []
    for request, (stage, (kind, cents)) in zip(prepare(seed, rows), CENTS.items(), strict=True):
        result = dapane.evaluate_conserving_ledger(request)
        execution = result["valuation_execution"]
        summary = result["totals"]
        # Recount from the original lines rather than the submitted quantities.
        count = sum(r["quantity"] for r in rows if r["payload_ref"].endswith("-stage-" + stage))
        unit = "presentation" if stage == "8" else "household_ticks"
        expected = Fraction(cents * count, 100)
        if (result["execution_mode"] != "native_dapane_verified" or execution["provider_revision"] != PIN
                or result["conservation"]["conserved"] is not True or result["run_id"] != request["run_id"]
                or summary["currency"] != "AUD" or summary["basis"] != "economic_cost"
                or Fraction(summary["exact"]) != expected or Fraction(summary["rounded"]) != expected
                or result["object_views"] != {"synthetic": dict(exact=summary["exact"], rounded=summary["rounded"])}
                or request["usage"][0]["target"] != kind or request["usage"][0]["unit"] != unit):
            raise ValueError("unexpected Dapane result")
        answer.append(dict(seed=seed, resource=kind, unit=unit, count=count, test_cents=count * cents,
                           input_digest=execution["input_digest"], output_digest=execution["output_digest"]))
    return answer

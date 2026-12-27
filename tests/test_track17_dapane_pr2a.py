# SPDX-License-Identifier: Apache-2.0
"""Synthetic offline verification tests for TRACK-17-PR-1 (dapane adapter + TRACK-11-PR-2a)."""

from __future__ import annotations

import hashlib
import json
import os
from unittest import mock
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from frontier import dapane_adapter as dapane
from frontier import track11_pr2a_audit as pr2a


SYNTHETIC = {"id": "invented-tower-case", "version": "1", "evidence": "synthetic",
             "access": "public", "validation": "unvalidated"}
FUNDING_INPUT = {"knowledge_cutoff": "2026-12-22", "nep_quote": {**dapane.IHACPA_NEP26_DEFAULT, "source": SYNTHETIC}}


def _priced_inputs(data):
    base = data.get("request", data)
    for row in base["quotes"]:
        row.update(kind="resource_use", source=dict(SYNTHETIC), components=[row["target"]])
    for row in base["usage"] + data.get("intervals", []):
        row.update(use_id=row["id"], kind="resource_use", source=dict(SYNTHETIC))
    return data


def _shared_tower_request() -> dict:
    return _priced_inputs({
        "run_id": "fnq-synthetic-tower-cost",
        "knowledge_cutoff": "2026-12-22",
        "policy": {
            "id": "fnq-economic-cost",
            "version": "1.0.0",
            "currency": "AUD",
            "price_year": 2026,
            "perspective": "health_focused_full_project",
            "basis": "economic_cost",
            "rounding": {"scale": 2, "mode": "half_even"},
        },
        "quotes": [
            {
                "id": "macro-tower-build",
                "target": "mbsp_macro_site",
                "unit": "site",
                "amount": "600000.00",
                "per_quantity": "1",
                "currency": "AUD",
                "price_year": 2026,
                "basis": "economic_cost",
                "valid_from": "2026-01-01",
                "valid_to": "2027-01-01",
                "known_from": "2026-01-01",
            },
            {
                "id": "field-maintenance",
                "target": "field_technician_hour",
                "unit": "hour",
                "amount": "120.00",
                "per_quantity": "1",
                "currency": "AUD",
                "price_year": 2026,
                "basis": "economic_cost",
                "valid_from": "2026-01-01",
                "valid_to": "2027-01-01",
                "known_from": "2026-01-01",
            },
        ],
        "usage": [
            {
                "id": "shared-tower-fnq-01",
                "target": "mbsp_macro_site",
                "unit": "site",
                "quantity": "1",
                "service_date": "2026-07-15",
                "quote_id": "macro-tower-build",
            },
            {
                "id": "maint-sa3-30602",
                "target": "field_technician_hour",
                "unit": "hour",
                "quantity": "25",
                "service_date": "2026-08-01",
                "quote_id": "field-maintenance",
                "attribution_object_id": "SA3-30602",
            },
        ],
        "allocations": [
            {
                "usage_id": "shared-tower-fnq-01",
                "shares": [
                    {
                        "target_id": "SA3-30602",
                        "share": {"numerator": "1", "denominator": "3"},
                    },
                    {
                        "target_id": "SA3-30605",
                        "share": {"numerator": "2", "denominator": "3"},
                    },
                ],
            }
        ],
    })


def _rate_boundary_interval_request() -> dict:
    """Synthetic parity fixture matching dapane/fixtures/intervals/rate-boundary.json."""
    return _priced_inputs({
        "schema_version": "0.1",
        "request": {
            "schema_version": "0.2",
            "run_id": "interval-reference",
            "knowledge_cutoff": "2026-02-03",
            "policy": {
                "id": "synthetic-cost",
                "version": "1",
                "currency": "AUD",
                "price_year": 2026,
                "perspective": "provider",
                "basis": "financial_cost",
                "rounding": {"scale": 2, "mode": "half_even"},
            },
            "quotes": [
                {
                    "id": "before",
                    "target": "field-engineer-time",
                    "unit": "hour",
                    "amount": "90",
                    "per_quantity": "1",
                    "currency": "AUD",
                    "price_year": 2026,
                    "basis": "financial_cost",
                    "valid_from": "2026-01-01",
                    "valid_to": "2026-02-01",
                    "known_from": "2026-01-01",
                },
                {
                    "id": "after",
                    "target": "field-engineer-time",
                    "unit": "hour",
                    "amount": "120",
                    "per_quantity": "1",
                    "currency": "AUD",
                    "price_year": 2026,
                    "basis": "financial_cost",
                    "valid_from": "2026-02-01",
                    "valid_to": "2027-01-01",
                    "known_from": "2026-01-01",
                },
            ],
            "usage": [],
        },
        "intervals": [
            {
                "id": "engineer-line",
                "target": "field-engineer-time",
                "unit": "hour",
                "quantity": "1",
                "start": "2026-01-31",
                "end": "2026-02-03",
                "quote_ids": ["before", "after"],
                "exposure": "uniform_calendar_day",
            }
        ],
    })


def _synthetic_hpf76_csv() -> bytes:
    header = (
        "sa3_code,sa3_name,state,financial_year,remoteness_area,seifa_quintile,"
        "erp,pph_count,pph_rate_per_100k,suppression_flag,iloc_code,iare_code\n"
    )
    rows = []
    # SA3 30602 (Outer Regional): complete usable across all 5 years
    for fy in ("2019-20", "2020-21", "2021-22", "2022-23", "2023-24"):
        rows.append(
            f"30602,Cairns - North,QLD,{fy},Outer Regional,3,52000,1450,2788.46,,,"
        )
    # SA3 30605 (Very Remote): low count/ERP suppressed in some years, small rate <20 in one year
    rows.append(
        "30605,Far North,QLD,2019-20,Very Remote,1,2400,25,1041.67,,,"
    )  # ERP < 2500 -> rate suppressed
    rows.append(
        "30605,Far North,QLD,2020-21,Very Remote,1,2600,18,692.31,,,"
    )  # count < 20 -> rate suppressed
    rows.append(
        "30605,Far North,QLD,2021-22,Very Remote,1,2600,3,115.38,,,"
    )  # count 1-4 -> both suppressed
    rows.append(
        "30605,Far North,QLD,2022-23,Very Remote,1,250,12,4800.00,,,"
    )  # ERP < 300 -> both suppressed
    rows.append("30605,Far North,QLD,2023-24,Very Remote,1,2600,n.p.,n.p.,suppressed,,")
    # Native ILOC stratum row: must be segregated with CARE hold, never pooled into SA3 stats
    rows.append(",,,2023-24,Very Remote,1,,,,,ILOC301001,IARE301")
    return (header + "\n".join(rows) + "\n").encode("utf-8")


def _write_file(root: Path, rel: str, content: bytes) -> tuple[str, int, str]:
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    return rel, len(content), hashlib.sha256(content).hexdigest()


class Track17DapaneAndPr2aTests(unittest.TestCase):
    def test_ledger_bridge_preserves_exact_ordered_amounts_and_reply_identity(self):
        from frontier import dapane_exchange as wire

        data = {"items": [None, True, {"amount": "987654321123456789.000000001", "unit": "cost"},
                          {"quantity": {"numerator": "17", "denominator": "31"}}, "text", 4]}
        binary = "3" * 64
        for method in ("evaluate", "evaluate-discount", "evaluate-intervals"):
            for parent in (None, wire.ipc.digest({"scenario": 7})):
                packet = wire.packet(method, binary, data, parent)
                self.assertEqual(packet, wire.packet(method, binary, data, parent))
                line, payload = packet.split(b"\n", 1)
                manifest = json.loads(line)
                self.assertEqual(manifest["schema_version"], "dhe.dapane.exchange.v1")
                self.assertEqual(manifest["provider_revision"], dapane.DAPANE_PINNED_REVISION)
                self.assertEqual(manifest["provider_binary_sha256"], binary)
                self.assertEqual(manifest["direction"], "reply" if parent else "request")
                self.assertEqual(manifest["request_sha256"], parent or wire.ipc.digest(data))
                self.assertTrue(manifest["public_promotion_hold"])
                self.assertEqual(manifest["format"], "arrow_ipc_stream")
                self.assertEqual(manifest["medallion_layer"], "gold")
                self.assertEqual(wire.unpack(method, binary, packet, parent), data)
                for changed in (packet[:-1], packet + b"junk", line, payload, json.dumps(data).encode()):
                    with self.assertRaises(ValueError):
                        wire.unpack(method, binary, changed, parent)
                for key in [*manifest, "unknown"]:
                    modified = wire.ipc.encode({**manifest, key: False}) + b"\n" + payload
                    with self.assertRaises(ValueError):
                        wire.unpack(method, binary, modified, parent)
                for name, pin, prior in ((method, "0" * 64, parent),
                                         ("evaluate" if method != "evaluate" else "evaluate-discount", binary, parent),
                                         (method, binary, "4" * 64)):
                    with self.assertRaises(ValueError):
                        wire.unpack(name, pin, packet, prior)

    def test_all_ledger_digests_require_exactly_64_lowercase_hex_characters(self):
        from frontier import dapane_exchange as wire

        binary = "f" * 64
        for method in wire.OPERATIONS:
            for parent in (None, wire.ipc.digest({"test": 1})):
                packet = wire.packet(method, binary, {"amount": "12.50"}, parent)
                line, body = packet.split(b"\n", 1)
                valid = json.loads(line)
                validator = wire.validator()
                validator.validate(valid)
                for field in ("provider_binary_sha256", "ipc_sha256", "payload_sha256", "request_sha256"):
                    for value in (valid[field] + "\n", "F" * 64, "f" * 63, "f" * 65, "g" * 64):
                        bad = {**valid, field: value}
                        with self.subTest(method=method, reply=bool(parent), field=field, value=value):
                            self.assertFalse(validator.is_valid(bad))
                            with self.assertRaises(ValueError):
                                wire.unpack(method, binary, wire.ipc.encode(bad) + b"\n" + body, parent)

    def test_ledger_manifest_cannot_be_overridden_by_batch_metadata(self):
        import pyarrow as pa
        from frontier import dapane_exchange as wire

        binary = "9" * 64
        for method in wire.OPERATIONS:
            for parent in (None, wire.ipc.digest({"scenario": 7})):
                raw = wire.packet(method, binary, {"amount": "1.00"}, parent)
                line, payload = raw.split(b"\n", 1)
                batch, = pa.ipc.open_stream(payload)
                out = pa.BufferOutputStream()
                with pa.ipc.new_stream(out, batch.schema) as writer:
                    writer.write_batch(batch, custom_metadata={"public_promotion_hold": "false"})
                body = out.getvalue().to_pybytes()
                meta = {**json.loads(line), "ipc_sha256": hashlib.sha256(body).hexdigest()}
                with self.subTest(method=method, reply=bool(parent)), self.assertRaises(ValueError):
                    wire.unpack(method, binary, wire.ipc.encode(meta) + b"\n" + body, parent)

    def test_ledger_bridge_refuses_unbound_amounts_before_execution(self):
        from frontier import dapane_exchange as wire

        binary = "d" * 64
        method = "evaluate"
        for bad in ({}, [], {"x": 1.5}, {"x": float("nan")}, {"x": [1, 2.25]}, {"x": 2 ** 63}):
            with self.assertRaises(ValueError):
                wire.packet(method, binary, bad)
        with self.assertRaises(ValueError):
            wire.packet("other", binary, {"x": 0})
        with self.assertRaises(ValueError):
            wire.packet(method, "wrong", {"x": 0})
        request = wire.packet(method, binary, {"items": ["1.25"]})
        with mock.patch.object(wire, "execute") as execute:
            with self.assertRaises(ValueError):
                wire.dispatch(method, binary, Path("."), request, "e" * 64)
            with self.assertRaises(ValueError):
                wire.dispatch(method, binary, Path("."), b'{"items":["1.25"]}', "e" * 64)
            execute.assert_not_called()

    def test_ledger_consumer_requires_a_typed_reply_for_the_current_request(self):
        from frontier import dapane_exchange as wire

        with mock.patch.object(wire, "dispatch", return_value=b'{"total":"100"}') as bridge:
            with self.assertRaises(ValueError):
                dapane._native_dapane_json("evaluate", {"items": ["1.25"]},
                                          provider_root=ROOT, provider_binary_sha256="c" * 64)
        bridge.assert_called_once()

    def test_native_outputs_preserve_exact_record_and_cash_syntax(self):
        req = _shared_tower_request()
        req["run_id"] = "rounding-λ"
        result = dapane.evaluate_conserving_ledger(req)
        report = result["native_report"]
        binary = result["valuation_execution"]["provider_binary_sha256"]
        for key, value in (("output_digest", "sha256:" + "0" * 64),
                           ("run_id", "changed"), ("input_digest", "sha256:" + "1" * 64)):
            with self.subTest(field=key), self.assertRaises(ValueError):
                dapane._valuation_execution({**report, key: value}, binary)
        for bad in ("+3.00", "3", "-1.00", "3.0", "3.000", "03.00", "1e2", "3.00\n", 3.0, None):
            with self.subTest(value=bad), self.assertRaises(ValueError):
                dapane._cash(bad, 2)

    def test_interval_has_a_native_scalar_replay_or_refuses(self):
        for value in (None, False, {}, 0, "", "  ", " ill-spaced ", "a\nb", "x" * 129):
            req = _rate_boundary_interval_request()
            req["intervals"][0]["attribution_object_id"] = value
            with self.subTest(target=value), self.assertRaises(ValueError):
                dapane.evaluate_interval_schedule(req)
        req = _rate_boundary_interval_request()
        req["intervals"][0]["id"] = "x" * 123
        with self.assertRaises(ValueError):
            dapane.evaluate_interval_schedule(req)
        req["intervals"][0]["id"] = "x" * 122
        result = dapane.evaluate_interval_schedule(req)
        scout = dapane.evaluate_conserving_ledger(result["replay_scalar_request"])
        self.assertEqual(scout["totals"]["exact"], result["totals"]["exact"])
        self.assertEqual(scout["native_report"]["totals"]["rounded"],
                         result["totals"]["sum_of_rounded_segments"])

    def test_rounding_large_products_does_not_relax_input_syntax(self):
        quantity = "999999999999999"
        with self.assertRaises(ValueError):
            dapane.parse_exact_fraction(quantity + "0")
        req = _shared_tower_request()
        req["usage"][0]["quantity"] = quantity
        self.assertEqual(dapane.evaluate_conserving_ledger(req)["totals"]["rounded"],
                         "599999999999999403000.00")
        req = _rate_boundary_interval_request()
        req["intervals"][0]["quantity"] = quantity
        self.assertEqual(dapane.evaluate_interval_schedule(req)["totals"]["sum_of_rounded_segments"],
                         "109999999999999890.00")
        result = dapane.evaluate_nwau_funding_view(
            activities=[dict(id="a", service_date="2026-08-15", nwau=quantity, source=SYNTHETIC)],
            **FUNDING_INPUT)
        self.assertEqual(result["views"]["funding"]["total_funding_rounded_aud"],
                         "7417999999999992582.00")

    def test_replay_is_insulated_from_input_and_evaluator_changes(self):
        def altered(request):
            request["policy"]["basis"] = "financial_cost"
            request["quotes"][0]["amount"] = "1"
            request["usage"][0]["source"]["access"] = "restricted"
            return {"totals": {"rounded": "603000.00"}}

        req = _shared_tower_request()
        with self.assertRaises(ValueError):
            dapane.evaluate_conserving_ledger(req, evaluator=altered)
        self.assertEqual(req["usage"][0]["source"]["access"], "public")
        result = dapane.evaluate_conserving_ledger(req)
        req["usage"][0]["source"]["access"] = "restricted"
        self.assertEqual(dapane.evaluate_conserving_ledger(result["replay_ledger_request"]), result)

        req = _rate_boundary_interval_request()
        result = dapane.evaluate_interval_schedule(req)
        req["request"]["policy"]["currency"] = "USD"
        req["intervals"][0]["source"]["access"] = "restricted"
        scalar = result["replay_scalar_request"]
        self.assertEqual(scalar["policy"]["currency"], "AUD")
        self.assertEqual(scalar["usage"][0]["source"]["access"], "public")
        self.assertEqual(dapane.evaluate_conserving_ledger(scalar)["totals"]["exact"], "110")

    def test_funding_does_not_relabel_conflicting_activity_or_quote_fields(self):
        activity = dict(id="a", service_date="2026-08-15", nwau="1.0", source=SYNTHETIC)
        quote = FUNDING_INPUT["nep_quote"]
        for field, value in (("unit", "hours"), ("currency", "USD"), ("kind", "resource_use"),
                             ("basis", "economic_cost"), ("price_year", 2022),
                             ("price_year", 2026.0), ("pricing_edition", "other")):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                dapane.evaluate_nwau_funding_view(
                    activities=[{**activity, field: value}], **FUNDING_INPUT)
        for field, value in (("kind", "resource_use"), ("basis", "financial_cost")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                dapane.evaluate_nwau_funding_view(
                    activities=[activity], nep_quote={**quote, field: value},
                    knowledge_cutoff=FUNDING_INPUT["knowledge_cutoff"])

    def test_rounding_and_replay_are_independent_of_the_decimal_context(self):
        from decimal import localcontext
        from fractions import Fraction

        with localcontext() as context:
            context.prec = 3
            for value, scale, expected in (
                (Fraction(10**32 + 1, 100), 2, "1" + "0" * 30 + ".01"),
                (Fraction(245, 2), 0, "122"), (Fraction(-247, 2), 0, "-124"),
                (Fraction(3, 2 * 10**8), 8, "0.00000002"),
                (Fraction(-3, 200), 2, "-0.02"),
            ):
                with self.subTest(value=value, scale=scale):
                    self.assertEqual(dapane.round_fraction_half_even(value, scale), expected)
            cost = dapane.evaluate_conserving_ledger(_shared_tower_request())
            self.assertEqual(cost["totals"]["rounded"], "603000.00")
            interval = _rate_boundary_interval_request()
            interval["request"]["quotes"][1]["amount"] = "120.03"
            split = dapane.evaluate_interval_schedule(interval)
            self.assertEqual(split["totals"]["sum_of_rounded_segments"], "110.02")

    def test_only_a_replayed_resource_ledger_can_accompany_funding(self):
        from copy import deepcopy

        activities = [dict(id="test", nwau="1", service_date="2026-08-15", source=SYNTHETIC)]

        def fund(ledger, **kwargs):
            return dapane.evaluate_nwau_funding_view(
                activities=activities, resource_cost_report=ledger, **{**FUNDING_INPUT, **kwargs})

        report = dapane.evaluate_conserving_ledger(_shared_tower_request())
        replay = fund(json.loads(json.dumps(report)))
        self.assertEqual(replay["views"]["resource_cost"]["total_exact_aud"], "603000")
        with self.assertRaises(ValueError):
            fund({"totals": {"currency": "USD", "basis": "economic_cost", "exact": True, "rounded": 2.5}})
        for field, value in (("currency", "USD"), ("basis", "financial_cost"),
                             ("rounded", "0.00"), ("exact", False)):
            altered = deepcopy(report)
            altered["totals"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                fund(altered)
        for key in ("native_report", "valuation_execution", "replay_ledger_request"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                fund({k: v for k, v in report.items() if k != key})
        with self.assertRaises(ValueError):
            fund(report, knowledge_cutoff="2026-12-21")
        with self.assertRaises(ValueError):
            fund(report, nep_quote={**FUNDING_INPUT["nep_quote"], "price_year": 2027})
        with self.assertRaises(ValueError):
            fund(report, nep_quote={k: v for k, v in FUNDING_INPUT["nep_quote"].items() if k != "pricing_edition"})

    def test_no_silent_ledger_rate_funding_or_discount_fallback(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            operations = [
                lambda: dapane.evaluate_conserving_ledger(_shared_tower_request()),
                lambda: dapane.evaluate_interval_schedule(_rate_boundary_interval_request()),
                lambda: dapane.evaluate_nwau_funding_view(
                    activities=[dict(id="a", service_date="2026-09-01", nwau="1", source=SYNTHETIC)],
                    **FUNDING_INPUT),
                lambda: dapane.discount_cash_flows(["240"], real_rate="0.05"),
                lambda: pr2a.compute_nep26_scenario_thresholds(
                    scenario_id="test", annual_project_resource_costs_aud=["5000"]),
            ]
            for operation in operations:
                with self.subTest(operation=operation), self.assertRaisesRegex(ValueError, "Dapane"):
                    operation()
            with self.assertRaises(ValueError):
                dapane.evaluate_conserving_ledger(_shared_tower_request(),
                    evaluator=lambda _: {"totals": {"rounded": "603000.00"}})

    def test_actual_ledger_distinguishes_pool_cents_from_exact_shares(self):
        req = _shared_tower_request()
        req["quotes"][0]["amount"] = "0.045"
        req["quotes"][1]["amount"] = "0.0002"
        out = dapane.evaluate_conserving_ledger(req)
        self.assertEqual(out["totals"]["exact"], "0.05")
        self.assertEqual(out["totals"]["rounded"], "0.05")
        self.assertEqual(out["object_views"]["SA3-30602"]["exact"], "0.02")
        self.assertEqual(out["native_report"]["totals"]["rounded"], "0.04")
        self.assertEqual(out["native_report"]["allocations"][0]["residual"], "0.00")
        self.assertEqual(out["native_report"]["object_totals"][0]["total"], "0.01")
        self.assertEqual(out["valuation_execution"]["mode"], "native_dapane_cli")
        with self.assertRaises(ValueError):
            dapane.evaluate_conserving_ledger(req, provider_root=Path(os.environ["DHE_DAPANE_ROOT"]))
        for section in ("quotes", "usage"):
            for change in (None, {**SYNTHETIC, "access": "restricted"}):
                bad = _shared_tower_request()
                bad[section][0]["source"] = change
                with self.assertRaises(ValueError):
                    dapane.evaluate_conserving_ledger(bad)
        double = _shared_tower_request()
        double["usage"][0]["attribution_object_id"] = "SA3-30602"
        with self.assertRaises(ValueError):
            dapane.evaluate_conserving_ledger(double)

    def test_conserving_shared_cost_allocation_charges_tower_once(self) -> None:
        req = _shared_tower_request()
        out = dapane.evaluate_conserving_ledger(req)
        self.assertEqual(out["provider"], "dapane")
        self.assertTrue(out["standalone_mchs_deprecated"])
        self.assertIsNone(out["standalone_mchs_dependency"])
        self.assertEqual(out["totals"]["rounded"], "603000.00")
        self.assertTrue(out["conservation"]["conserved"])
        self.assertEqual(out["conservation"]["exact_residual"], "0")
        self.assertTrue(out["conservation"]["double_counting_prevented"])
        # SA3-30602 gets 1/3 * 600,000 + 3,000 = 203,000.00; SA3-30605 gets 400,000.00
        self.assertEqual(out["object_views"]["SA3-30602"]["rounded"], "203000.00")
        self.assertEqual(out["object_views"]["SA3-30605"]["rounded"], "400000.00")

        # Native evaluator hook cross-checks conservation
        verified = dapane.evaluate_conserving_ledger(
            req, evaluator=lambda _r: {"totals": {"rounded": "603000.00"}}
        )
        self.assertEqual(verified["execution_mode"], "native_dapane_verified")

        # Non-conserving shares (sum != 1) must be refused
        bad = _shared_tower_request()
        bad["allocations"][0]["shares"][1]["share"] = {
            "numerator": "1",
            "denominator": "2",
        }
        with self.assertRaises(ValueError):
            dapane.evaluate_conserving_ledger(bad)

    def test_interval_rate_boundary_matches_dapane_fixture(self) -> None:
        out = dapane.evaluate_interval_schedule(_rate_boundary_interval_request())
        self.assertEqual(len(out["segments"]), 2)
        self.assertEqual(out["segments"][0]["amount_rounded"], "30.00")
        self.assertEqual(out["segments"][1]["amount_rounded"], "80.00")
        self.assertEqual(out["totals"]["rounded_from_exact"], "110.00")
        self.assertEqual(out["totals"]["sum_of_rounded_segments"], "110.00")
        # Replay scalar request must produce identical total
        replayed = dapane.evaluate_conserving_ledger(out["replay_scalar_request"])
        self.assertEqual(replayed["totals"]["rounded"], "110.00")

        # Uncovered gap between quotes must fail
        gap_req = _rate_boundary_interval_request()
        gap_req["request"]["quotes"][1]["valid_from"] = "2026-02-02"
        with self.assertRaises(ValueError):
            dapane.evaluate_interval_schedule(gap_req)

        # Overlapping quote windows must fail
        overlap_req = _rate_boundary_interval_request()
        overlap_req["request"]["quotes"][0]["valid_to"] = "2026-02-02"
        with self.assertRaises(ValueError):
            dapane.evaluate_interval_schedule(overlap_req)

    def test_absorbed_nwau_nep26_keeps_funding_separate_from_opportunity_cost(
        self,
    ) -> None:
        resource_report = dapane.evaluate_conserving_ledger(_shared_tower_request())
        nwau_report = dapane.evaluate_nwau_funding_view(
            activities=[
                {
                    "id": "pph-acute-synthetic-01",
                    "classification_code": "SYNTHETIC-PPH-DRG",
                    "service_date": "2026-08-15",
                    "nwau": "1.25", "source": SYNTHETIC,
                }
            ],
            resource_cost_report=resource_report, **FUNDING_INPUT,
        )
        self.assertEqual(nwau_report["profile"], "dapane-mchs-atlas/0.1")
        self.assertTrue(nwau_report["standalone_mchs_deprecated"])
        self.assertFalse(nwau_report["opportunity_cost_combined_with_funding"])
        self.assertTrue(nwau_report["combined_total_omitted"])
        self.assertIsNone(nwau_report["causal_effect"])
        self.assertIsNone(nwau_report["qaly_gain"])
        self.assertIsNone(nwau_report["icer"])
        # 1.25 * 7418 = 9272.50 AUD
        self.assertEqual(
            nwau_report["views"]["funding"]["total_funding_rounded_aud"], "9272.50"
        )
        self.assertEqual(
            nwau_report["views"]["resource_cost"]["total_rounded_aud"], "603000.00"
        )

        # Out-of-window service date must be refused
        with self.assertRaises(ValueError):
            dapane.evaluate_nwau_funding_view(
                activities=[
                    {"id": "bad-date", "service_date": "2025-08-15", "nwau": "1.0", "source": SYNTHETIC}
                ], **FUNDING_INPUT
            )

    def test_rejects_floats_booleans_nominal_real_mismatch_and_duplicate_keys(
        self,
    ) -> None:
        with self.assertRaises(ValueError):
            dapane.parse_exact_fraction(1.25)
        with self.assertRaises(ValueError):
            dapane.parse_exact_fraction(True)
        with self.assertRaises(ValueError):
            dapane.parse_strict_json(b'{"a": 1, "a": 2}')
        with self.assertRaises(ValueError):
            dapane.parse_strict_json(b'{"x": NaN}')
        with self.assertRaises(ValueError):
            dapane.discount_cash_flows(["100"], real_rate="0.05", basis="nominal")

    def test_hpf76_sa3_suppression_propagation_and_care_hold(self) -> None:
        records = pr2a._parse_hpf76_csv(_synthetic_hpf76_csv())
        audit = pr2a.audit_hpf76_sa3_panel(records)
        self.assertEqual(audit["epistemic_class"], "derived_descriptive")
        self.assertFalse(audit["suppression_policy"]["suppressed_coerced_to_zero"])
        self.assertEqual(audit["panel_coverage"]["unique_sa3_count"], 2)
        self.assertEqual(audit["panel_coverage"]["total_sa3_rows"], 10)
        # Only SA3 30602 has all 5 years unsuppressed for count and rate
        self.assertEqual(audit["panel_coverage"]["sap_min_5yr_count_sa3s"], 1)
        self.assertEqual(audit["panel_coverage"]["sap_min_5yr_rate_sa3s"], 1)
        # Very Remote: 5 rows -> 3 count-suppressed (60.00%), 5 rate-suppressed (100.00%)
        vr = audit["by_remoteness_area"]["Very Remote"]
        self.assertEqual(vr["count_suppression_share_pct"], "60.00")
        self.assertEqual(vr["rate_suppression_share_pct"], "100.00")
        # CARE safeguards segregated ILOC/IARE row without pooling into SA3 stats
        self.assertEqual(audit["care_safeguards"]["iloc_iare_rows_segregated"], 1)
        self.assertTrue(audit["care_safeguards"]["care_governance_receipt_required"])
        self.assertTrue(audit["care_safeguards"]["care_public_promotion_hold"])
        self.assertEqual(audit["care_safeguards"]["external_outreach_emails_sent"], 0)
        self.assertEqual(audit["scientific_status"]["causal"], "not_estimable")
        self.assertEqual(audit["scientific_status"]["economic"], "not_estimable")

    def test_nep26_scenario_thresholds_and_governance_freeze_preserve_track11_holds(
        self,
    ) -> None:
        thresholds = pr2a.compute_nep26_scenario_thresholds(
            scenario_id="fnq_mbsp_5yr_synthetic",
            annual_project_resource_costs_aud=[
                "500000",
                "40000",
                "40000",
                "40000",
                "40000",
            ],
        )
        self.assertEqual(thresholds["epistemic_class"], "modelled_scenario")
        self.assertFalse(thresholds["opportunity_cost_combined_with_funding"])
        self.assertEqual(thresholds["scientific_status"]["causal"], "not_estimable")
        self.assertEqual(thresholds["scientific_status"]["economic"], "not_estimable")
        self.assertIsNone(thresholds["scientific_status"]["icer"])
        by_id = {row["rate_id"]: row for row in thresholds["discount_rate_scenarios"]}
        self.assertEqual(
            by_id["pbac_sensitivity_0pct"]["resource_opportunity_cost_pv_aud"],
            "660000.00",
        )
        # Monotonic present value ordering: 0% > 3.5% > 5% > 7%
        pvs = [
            float(by_id[k]["resource_opportunity_cost_pv_aud"])
            for k in (
                "pbac_sensitivity_0pct",
                "pbac_sensitivity_3_5pct",
                "pbac_primary_5pct",
                "qld_paf_sensitivity_7pct",
            )
        ]
        self.assertEqual(pvs, sorted(pvs, reverse=True))

        freeze = pr2a.build_governance_freeze_record()
        self.assertEqual(
            set(freeze["frozen_governance_gates"]),
            {"reviewed_estimand", "perspective_and_horizon", "discounting"},
        )
        self.assertEqual(len(freeze["remaining_blocked_empirical_gates"]), 7)
        self.assertFalse(freeze["scientific_status"]["empirical_design_accepted"])
        self.assertFalse(freeze["scientific_status"]["economic_model_accepted"])
        self.assertEqual(freeze["emails_sent"], 0)

    def test_offline_cli_manifest_replay_and_security_refusals(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "external_hpf76"
            csv_bytes = _synthetic_hpf76_csv()
            rel, nbytes, sha = _write_file(root, "aihw/hpf76_sa3.csv", csv_bytes)
            t_rel, t_bytes, t_sha = _write_file(
                root,
                "terms/aihw_cc_by_4.txt",
                b"AIHW CC BY 4.0 archived licence terms\n",
            )
            manifest_path = Path(tmp) / "manifest.json"
            manifest = {
                "schema_version": 1,
                "country_code": "AU",
                "data_policy": "public_open_data_only",
                "hpf76_source": {
                    "id": "AIHW_HPF76_NATIONAL_SA3",
                    "licence": "CC BY 4.0",
                    "format": "csv",
                    "path": rel,
                    "bytes": nbytes,
                    "sha256": sha,
                    "terms_url": "https://www.aihw.gov.au/about-our-data/copyright",
                    "terms_path": t_rel,
                    "terms_bytes": t_bytes,
                    "terms_sha256": t_sha,
                },
            }
            manifest_path.write_text(
                json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
            )

            out_path = Path(tmp) / "pr2a_receipt.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    "-IB",
                    str(ROOT / "frontier/track11_pr2a_audit.py"),
                    "--offline",
                    "--manifest",
                    str(manifest_path),
                    "--source-root",
                    str(root),
                    "--output",
                    str(out_path),
                ],
                check=False,
                capture_output=True,
                timeout=15,
            )
            self.assertEqual(
                proc.returncode, 0, proc.stderr.decode("utf-8", errors="replace")
            )
            report = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertEqual(report["slice_id"], "TRACK-17-PR-1")
            self.assertEqual(report["increment_id"], "TRACK-11-PR-2a")
            self.assertEqual(report["source_receipt"]["terms_sha256"], t_sha)
            self.assertEqual(report["scientific_status"]["causal"], "not_estimable")

            # Tampering one byte must fail cleanly without traceback
            (root / rel).write_bytes(csv_bytes.replace(b"1450", b"1451"))
            bad = subprocess.run(
                [
                    sys.executable,
                    "-IB",
                    str(ROOT / "frontier/track11_pr2a_audit.py"),
                    "--offline",
                    "--manifest",
                    str(manifest_path),
                    "--source-root",
                    str(root),
                ],
                check=False,
                capture_output=True,
                timeout=15,
            )
            self.assertEqual(bad.returncode, 2)
            self.assertNotIn(b"Traceback", bad.stderr)

            # Refuse symlink, traversal, unreviewed licence, missing terms
            outside = Path(tmp) / "outside.csv"
            outside.write_bytes(csv_bytes)
            link = root / "link.csv"
            link.symlink_to(outside)
            (root / rel).write_bytes(csv_bytes)
            for label, override in (
                ("symlink", {"path": "link.csv"}),
                ("traversal", {"path": "../outside.csv"}),
                ("bad_licence", {"licence": "Proprietary"}),
                ("missing_terms", {"terms_sha256": ""}),
            ):
                bad_m = json.loads(json.dumps(manifest))
                bad_m["hpf76_source"].update(override)
                m_path = Path(tmp) / f"bad_{label}.json"
                m_path.write_text(json.dumps(bad_m), encoding="utf-8")
                with self.subTest(case=label), self.assertRaises(ValueError):
                    pr2a.replay_hpf76_manifest(m_path, root)

    def test_dapane_adapter_hardening_decimal_precision_interval_and_cost_basis(
        self,
    ) -> None:
        from decimal import Decimal
        from fractions import Fraction

        # 1. Exact rendering of >28-digit terminating fraction without precision loss
        high_prec = Fraction(10**28 + 1, 10**28)
        self.assertEqual(
            dapane.format_exact_fraction(high_prec), "1." + ("0" * 27) + "1"
        )

        # 2. Decimal inputs in usage/quotes/allocations normalize before request hashing
        req_dec = _shared_tower_request()
        req_dec["quotes"][1]["amount"] = Decimal("120.00")
        req_dec["usage"][1]["quantity"] = Decimal(25)
        out_dec = dapane.evaluate_conserving_ledger(req_dec)
        self.assertEqual(out_dec["totals"]["rounded"], "603000.00")
        self.assertEqual(len(out_dec["request_sha256"]), 64)

        # 3. Interval schedule rejects quote currency/price_year/basis mismatch
        for field, bad_val in (
            ("currency", "USD"),
            ("price_year", 2025),
            ("basis", "economic_cost"),
        ):
            bad_iv = _rate_boundary_interval_request()
            bad_iv["request"]["quotes"][0][field] = bad_val
            with self.subTest(mismatch=field), self.assertRaises(ValueError):
                dapane.evaluate_interval_schedule(bad_iv)

        # 4. Financial-basis ledger is labelled financial_expenditure_cost, not opportunity cost
        fin_req = _shared_tower_request()
        fin_req["policy"]["basis"] = "financial_cost"
        for q in fin_req["quotes"]:
            q["basis"] = "financial_cost"
        fin_report = dapane.evaluate_conserving_ledger(fin_req)
        nwau_fin = dapane.evaluate_nwau_funding_view(
            activities=[
                {"id": "fin-act-01", "service_date": "2026-08-15", "nwau": "1.0", "source": SYNTHETIC}
            ],
            resource_cost_report=fin_report, **FUNDING_INPUT,
        )
        self.assertEqual(
            nwau_fin["views"]["resource_cost"]["view_type"],
            "financial_expenditure_cost",
        )
        self.assertEqual(nwau_fin["views"]["resource_cost"]["basis"], "financial_cost")


if __name__ == "__main__":
    unittest.main()

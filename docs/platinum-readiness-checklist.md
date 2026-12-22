# Conceptual Platinum Readiness Checklist (TRACK-18-PR-2)

Status: **conceptual promotion boundary only** (22 December 2026).

`src/medallion.rs` remains strictly three-tier (**Bronze**, **Silver**,
**Gold**). No fourth Platinum storage enum or Rust schema variant is added
until automated public-release workflows justify it.

## Four-Gate Platinum Promotion Boundary

A Gold table or offline Atlas bundle may be labelled **Platinum-ready** only
when all four gates pass simultaneously:

1. **Gate 1 — Licence Separation (`licence_separation`):**
   - Every record declares an explicit licence (`CC BY 4.0` for Commonwealth
     public sources such as ABS, AIHW, BoM, ACMA, ACCC; `CC BY-NC-SA 4.0` for
     derived indexes such as PHIDU or ADII).
   - `CC BY-NC-SA 4.0` strata are partitioned separately and never relabelled
     under a `CC BY 4.0` bundle header.
2. **Gate 2 — Non-Reconstructable Suppression
   (`non_reconstructable_suppression`):**
   - `suppressed` and `unknown` cells retain `null` numeric values and are
     never coerced to `0`.
   - When a state or territory total is published, no state may contain a
     single isolated suppressed SA3 cell that could be reconstructed by
     subtraction (secondary suppression required).
3. **Gate 3 — Epistemic Badge (`epistemic_badge`):**
   - Every record carries an explicit epistemic class (`observed`,
     `derived_descriptive`, `modelled_scenario`, `partial_id_bound`,
     `suppressed`, or `unknown`).
   - `causal_estimate` is refused while `TRACK-11` empirical holds remain
     `not_estimable`.
   - Synthetic demonstration bundles must carry `synthetic_demonstration =
     true` and `data_origin = synthetic_benchmark_not_empirical_au_data`.
4. **Gate 4 — CARE Governance Receipt (`care_governance_receipt`):**
   - Any bundle containing First Nations `ILOC` or `IARE` strata triggers an
     automatic public-promotion hold (`public_promotion_hold = true`) unless a
     signed governance receipt supplies non-empty `receipt_id` and `signed_by`
     fields.
   - Zero external custodian outreach or email transmission occurs in this
     repository (`emails_sent = 0`).

## Zero-Server Offline Atlas Pattern

`tools/australian-atlas/` extends `tools/mobile-audit/` with:

- Strict Content-Security-Policy (`default-src 'none'; connect-src 'none';
  form-action 'none'`) blocking all runtime network calls.
- Local-only inspection of SA3 Atlas JSON bundles and 127-byte PMTiles v3
  archive headers (verifying Australia-only geographic bounds).
- WCAG 2.1 AA/AAA accessible contrast (`>= 4.5:1` across all UI colour pairs;
  `>= 7.0:1` for primary body text) and diagonal hatching for suppressed,
  unknown, and low-support SA3 tiles.
- Exact parity between the browser ES module (`tools/australian-atlas/atlas.mjs`)
  and the offline Python verifier (`frontier/australian_atlas.py`).

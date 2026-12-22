# Conceptual Platinum Readiness Checklist (TRACK-18-PR-2)

Status: **conceptual promotion boundary only** (22 December 2026).

`src/medallion.rs` remains strictly three-tier (**Bronze**, **Silver**,
**Gold**). No fourth Platinum storage enum or Rust schema variant is added
until automated public-release workflows justify it.

## Four-Gate Platinum Promotion Boundary

A Gold table or offline Atlas bundle may be labelled **Platinum-ready** only
when all four gates pass simultaneously:

1. **Gate 1 — Licence Separation (`licence_separation`):**
   - Every record preserves its exact admitted source licence from
     `conductor/sources.json` (for example `CC BY 4.0` for ABS/AIHW public
     releases, `CC BY 3.0` / `CC BY 3.0 AU` where resource notices specify 3.0,
     `CC BY 2.5 AU` for the ACCC site inventory catalogue,
     `ACMA RRL bespoke licence` for ACMA radiocommunications technical
     registers, `CC BY-NC-SA 3.0 AU` for PHIDU `SRC-G06-PHIDU`, and
     `CC BY-NC-SA 4.0` for ADII).
   - Distinct licence variants remain separated per record
     (`declared_bundle_licence = "separated_by_record"` whenever multiple
     variants appear) and are never substituted or relabelled under a single
     blanket header.
2. **Gate 2 — Non-Reconstructable Suppression
   (`non_reconstructable_suppression`):**
   - `suppressed` and `unknown` cells retain `null` numeric values and are
     never coerced to `0`.
   - `value_status` and `epistemic_class` must agree bidirectionally: a record
     cannot pair `epistemic_class = "suppressed"` (or `"unknown"`) with
     `value_status = "observed"` / `"low_support"`, or vice versa.
   - When a state or territory total is published, no `(state, geography_type)`
     stratum (`SA3`, `ILOC`, or `IARE`) may contain a single isolated suppressed
     cell that could be reconstructed by subtraction — complementary suppression
     must occur within the same geographic aggregation level (an `ILOC`
     suppression cannot protect an isolated `SA3` cell).
3. **Gate 3 — Epistemic Badge (`epistemic_badge`):**
   - Every record carries an explicit epistemic class (`observed`,
     `derived_descriptive`, `modelled_scenario`, `partial_id_bound`,
     `suppressed`, or `unknown`).
   - `causal_estimate` is refused while `TRACK-11` empirical holds remain
     `not_estimable`.
   - `synthetic_demonstration` must be consistent with `data_origin` and bundle
     provenance: synthetic bundles (e.g.
     `data_origin = synthetic_benchmark_not_empirical_au_data`) fail Gate 3 if
     `synthetic_demonstration` is set to `false`.
4. **Gate 4 — CARE Governance Receipt (`care_governance_receipt`):**
   - Any bundle containing First Nations `ILOC` or `IARE` strata triggers an
     automatic public-promotion hold (`public_promotion_hold = true`, rendered
     as `CARE HOLD`) unless a signed governance receipt supplies non-empty
     `receipt_id` and `signed_by` fields (clearing the hold to
     `CARE GOVERNED`).
   - Zero external custodian outreach or email transmission occurs in this
     repository (`emails_sent = 0`).

## Zero-Server Offline Atlas Pattern

`tools/australian-atlas/` extends `tools/mobile-audit/` with:

- Classic non-module scripts (`tools/australian-atlas/atlas.js`,
  `tools/australian-atlas/page.js`) that open directly from disk (`file://`)
  without CORS failures or a local HTTP server, and construct SVG DOM nodes
  via `createElementNS` / `textContent` (no `DOMParser` or `innerHTML`).
- Strict Content-Security-Policy (`default-src 'none'; connect-src 'none';
  form-action 'none'`) blocking all runtime network calls.
- Local-only inspection of SA3 Atlas JSON bundles and 127-byte PMTiles v3
  archive headers (verifying Australia-only geographic bounds).
- WCAG 2.1 AA/AAA accessible contrast (`>= 4.5:1` across all UI colour pairs;
  `>= 7.0:1` for primary body text) and diagonal hatching for suppressed,
  unknown, and low-support SA3 tiles.
- Exact parity between the browser/Node script (`tools/australian-atlas/atlas.js`)
  and the offline Python verifier (`frontier/australian_atlas.py`).

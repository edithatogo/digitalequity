# TRACK-17-PR-3: October 2024 Australian 3G Shutdown Feasibility Memo

Status: **exploratory feasibility only** (22 December 2026).
No empirical causal effect, QALY, or ICER is produced or authorised.

## Event Timeline & Anticipation Window

- **15 December 2023 (`2023-12`):** TPG/Vodafone gradual 3G closure begins
  staggered national exposure changes (per AMTA closure fact sheet).
- **December 2023–October 2024:** Anticipation, gradual closure, and
  device-upgrade exclusion window; do not treat these months (or financial
  years `2023-24` and `2024-25` overlapping them) as clean pre- or post-periods.
- **October 2024 (`2024-10`):** Telstra and Optus 3G shutdown anchor month.

## Panel Support Requirements (`~340` Australian SA3s)

- **Independent clusters:** `>= 20` longitudinally supported unsuppressed SA3s
  (`>= 5` high-exposure and `>= 5` low-exposure).
- **Shared contemporaneous period depth:** `>= 3` shared clean pre-periods
  wholly before `2023-12` and `>= 2` shared post-periods wholly after `2024-10`,
  each with contemporaneous observed support in both exposure strata.
- **Suppression handling:** Retain `suppressed`, `missing`, and
  `not_applicable` states as `null`; never coerce unavailable cells to zero.
- **CARE Principles:** Any `ILOC` or `IARE` stratum triggers a structural
  public-promotion hold requiring explicit non-empty `receipt_id` and
  `signed_by` fields in a signed governance receipt.
- **Explicit `pymars` interoperability verification:** Run
  `tests/verify_track17_pymars_interop.py` inside an environment with pinned
  `numpy` and `edithatogo/mars` (`pymars`); missing dependencies fail
  explicitly rather than passing silently.

## Identification Risks & Scope Limits

- **Exposure measurement:** Aggregate SA3 data cannot measure individual
  handset or medical-device 3G dependency (ecological inference risk).
- **Spillovers & SUTVA:** Radio footprints and patient travel cross SA3
  boundaries; neighbouring exposure must be modelled separately.
- **Reversible/continuous dose:** Future estimator extensions should add
  de Chaisemartin and D'Haultfoeuille `DID_M` / `DID_l` alongside the
  existing Callaway-Sant'Anna bridge in `tools/outcomes_estimator.py`.
- **Partial identification:** Use HonestDiD (`relative_magnitudes` /
  `smoothness`) and Manski missingness-widened bounds tagged
  `partial_id_bound` whenever point identification is contested.

## Preserved TRACK-11 Holds

- `causal.status = not_estimable`, `economic.status = not_estimable`.
- `causal_effect = null`, `qaly_gain = null`, `icer = null`.

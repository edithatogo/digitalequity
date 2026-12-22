# TRACK-19-PR-1 — Australian UOMO Paradox Diffusion & Complementarity

Status: **completed (modelled scenario contract)** — 22 December 2026.

## Policy Framing: The 2026–2028 Australian UOMO Paradox

Australia's Universal Outdoor Mobile Obligation (UOMO, scheduled from December
2027 via Direct-to-Device LEO satellite SMS and voice) expands **outdoor
emergency calling reach** across remote Australia, but outdoor-only D2D
coverage does not by itself close the **indoor video telehealth** divide:

- Indoor video telehealth depends simultaneously on **indoor-capable broadband**
  (4G/5G indoor signal or NBN Fixed Wireless / Sky Muster / fixed LEO),
  **household affordability**, and **digital ability** (the compounding barriers
  indexed in `TRACK-16-PR-2`), as well as power and backhaul resilience during
  severe weather events such as Far North Queensland cyclones (`TRACK-16-PR-1`).
- Consequently, an outdoor-only D2D rollout lifts outdoor emergency calling
  share while leaving a persistent **UOMO Paradox gap**
  (`emergency_outdoor_calling_share - indoor_video_telehealth_share`) unless
  bundled with indoor broadband, affordability, and digital-ability support.

## `innovate` Kernel Contracts Implemented (`frontier/uomo_paradox_diffusion.py`)

Pinned sibling reference: `edithatogo/innovate` revision
`61dffae29d6aecb860e2fa6b663a60968f7b1067` (contract `0.7.0a1`).

1. **`norton_bass` (`variant = "successive_generations"`):**
   Four overlapping Australian generations anchored to `t = 0.0` at `2020-01`:
   - Generation 1 (`t = 0.0`): Legacy 3G cellular (TPG/Vodafone Dec 2023 and
     Telstra/Optus Oct 2024 shutdown cannibalization).
   - Generation 2 (`t = 1.0`): Terrestrial 4G/5G macro cellular.
   - Generation 3 (`t = 3.0`): NBN Fixed Wireless / Sky Muster / LEO fixed
     broadband substitution control.
   - Generation 4 (`t = 7.92`, Dec 2027): UOMO Direct-to-Device outdoor SMS/voice.
   Returns both active levels and exact analytical signed derivatives
   (`signed_derivative_not_gross_incidence`). Active legacy 3G availability in
   the emergency-calling share applies the Dec 2023 TPG / Oct 2024 Telstra+Optus
   shutdown schedule (`1.0` before Dec 2023, `0.80` during Dec 2023–Oct 2024,
   and `0.0` from Oct 2024 onward) without altering the raw Norton–Bass levels.
2. **`multi_product`:**
   Competitive diffusion ODE coupling terrestrial 4G/5G, fixed wireless/LEO
   broadband, and outdoor D2D (`p_i, q_i, m_i, alpha_i_j`). In UOMO scenarios,
   it is launch-gated in two phases at Dec 2027: a 2-product pre-launch phase
   with D2D inactive (`0.0`) and no D2D competitive terms, handing off cleanly
   to a 3-product post-launch phase at `UOMO_D2D_LAUNCH_YEAR`.
3. **`complementary_goods`:**
   Coupled diffusion ODE (`k1, k2, c1, c2`) linking indoor-capable broadband
   and household affordability/digital ability across three comparable
   `modelled_scenario` runs:
   - `baseline_uomo_outdoor_only`
   - `bundled_indoor_affordability_ability`
   - `cyclone_resilience_stress`
4. **`split_conformal` (`calibrate_prediction_intervals`):**
   Exact mirror of `innovate-core/src/calibration.rs` compatible with
   `TRACK-13` disjoint block holdout conventions: pre-Dec 2027 calibration rows
   (`holdout = 0.0`, block `cal_pre_uomo`) determine the conformal quantile
   `ceil((n_cal + 1) * confidence)`; post-Dec 2027 evaluation rows
   (`holdout = 1.0`, block `eval_post_uomo`) never influence interval width.
  Exported Arrow/JSON interval fields are confidence-neutral
  (`telehealth_interval_confidence`, `telehealth_lower`, `telehealth_upper`,
  and summary `split_conformal_confidence` / `split_conformal_half_width`).

## Polars / Arrow Output & Live Interoperability Verification

- The offline CLI writes a deterministic JSON bundle with explicit
  `arrow_schema` column definitions, `deterministic_replay_sha256`, optional
  `--innovate-requests` native payload export, and optional `--arrow-ipc`
  Polars/Arrow IPC file output when `polars` is installed.
- `tests/verify_track19_innovate_interop.py` is an explicit dependency-backed
  interoperability driver that fails non-zero when `polars` or `innovate` is
  missing and verifies live numerical parity against `innovate` plus Polars
  Arrow IPC roundtrip when present.

## Epistemic & Governance Guardrails

- **Australia-only (`AU`)**, **public/open data only**, `emails_sent = 0`.
- Default runs are explicitly stamped `synthetic_demonstration = true` and
  `data_origin = synthetic_benchmark_not_empirical_au_data`.
- All trajectories carry `epistemic_class = "modelled_scenario"`;
  `causal_estimate` is refused while `TRACK-11` holds remain `not_estimable`
  (`causal_effect = null`, `qaly_gain = null`, `icer = null`).
- Standalone `mchs` NWAU remains deprecated (`standalone_mchs_dependency = null`).
- Any `ILOC`/`IARE` stratum triggers an automatic `care_governance_receipt`
  public-promotion hold (`public_promotion_hold = true`) with zero external
  outreach.
- `src/medallion.rs` remains strictly three-tier (Bronze/Silver/Gold).

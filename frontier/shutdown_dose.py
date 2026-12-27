# SPDX-License-Identifier: Apache-2.0
"""TRACK-23-PR-2. Fixed Australian shutdown scenario, with no empirical input path."""
from __future__ import annotations

from hashlib import sha256
import json
import math
from numbers import Real
from statistics import fmean
import warnings

from frontier import quasi_experimental_frontier as bounds
from tools import outcomes_estimator as binary

MONTHS = ("2023-07", "2023-08", "2023-09", "2023-10", "2023-11",
          "2024-11", "2024-12", "2025-01", "2025-02", "2025-03")
DESIGN = "f6fea7b32acaf1a953a8df774504596845dd3d83d6a3038cdb99a307bf2ae88e"
SCREENED = "cb79eeaf4b92f2a455608aeeaffa4d36d66161abe768b980e30bf190026c33b9"
SEED = 23122026


def fixture():
    """Paired invented areas, never-exposed comparisons and a fixed site share."""
    rows = []
    for uid in range(1, 141):
        # Seven dose levels, four replicates each, two direct cohorts and
        # a separate comparison area across each imagined boundary.
        source = uid if uid <= 56 else uid - 56 if uid <= 112 else None
        start = (6 if source <= 28 else 8) if source else 0
        count = 1 + (uid - 1) % 28 // 4
        dose = count / 8
        neighbour = uid + 56 if uid <= 56 else source
        for t in range(1, 11):
            # One shock per pair and period. The signs cancel exactly.
            key = f"{SEED}:{(uid-1)//2}:{t}".encode("ascii")
            noise = (1 + sha256(key).digest()[0]) * (1 if uid % 2 else -1)
            y = .25 + (uid % 5) / 128 + t / 128 + noise / 16384
            if uid <= 56:
                y += t / 512
                if t >= start:
                    y += dose / 8
            elif source and t >= start:
                y += dose / 16
            rows.append(dict(unit_id=uid, time=t, month=MONTHS[t - 1], value=y,
                             cohort=start if uid <= 56 else 0, neighbour=neighbour,
                             only_3g=count if uid <= 56 else 0, sites=8, status="observed",
                             source="invented", geography_type="synthetic_area", synthetic=True))
    return rows


def fingerprint(rows):
    return sha256(json.dumps(rows, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()).hexdigest()


def _curves(rows):
    if fingerprint(rows) not in (DESIGN, SCREENED):
        raise ValueError("unknown dose support")
    import moderndid
    import pandas as pd

    grid = [i / 8 for i in range(1, 8)]
    frame = pd.DataFrame([dict(unit=r["unit_id"], period=r["time"], cohort=r["cohort"],
                               share=r["only_3g"] / r["sites"], y=r["value"]) for r in rows])
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        fit = moderndid.cont_did(
            frame, yname="y", tname="period", idname="unit", gname="cohort", dname="share",
            control_group="nevertreated", anticipation=0, base_period="universal",
            treatment_type="continuous", target_parameter="level", aggregation="dose",
            dose_est_method="parametric", dvals=grid, degree=1, num_knots=0, cband=False,
            biters=199, random_state=SEED, backend="numpy")

    def numeric(value):
        if not isinstance(value, Real) or isinstance(value, bool) or not math.isfinite(value):
            raise ValueError("invalid dose output")
        return float(value)

    levels = list(map(numeric, fit.att_d))
    slopes = list(map(numeric, fit.acrt_d))
    overall = numeric(fit.overall_att)
    if list(map(numeric, fit.dose)) != grid or len(levels) != len(grid) or len(slopes) != len(grid):
        raise ValueError("incomplete dose support")
    return dict(dose=grid, levels=levels, slopes=slopes, overall=overall)


def _events(rows):
    if fingerprint(rows) != SCREENED:
        raise ValueError("invalid event support")
    panel = [dict(unit_id=r["unit_id"], cluster_id=r["unit_id"], value=r["value"],
                  time=r["time"], cohort=r["cohort"], weight=1.) for r in rows]
    fit = binary.estimate(dict(schema_version=binary.SCHEMA_VERSION, rows=panel,
        options=dict(control_group="nevertreated", anticipation=0, base_period="universal",
                     inference="analytical", bootstrap_iterations=199, seed=SEED, alpha=.05)))
    overlap = [r for r in fit["dynamic"] if -4 <= r["event_time"] <= 2]
    shared = {r["event_time"]: r for r in overlap}
    if len(overlap) != 7 or set(shared) != set(range(-4, 3)):
        raise ValueError("unbalanced event window")
    for k, r in shared.items():
        expected = [dict(cohort=g, time=g+k, weight=.5, total_unit_weight=28., n_units=28)
                    for g in (6, 8)]
        status = "normalized_reference" if k == -1 else "estimated"
        if r.get("estimate_status") != status:
            raise ValueError("unexpected event status")
        if r["cohort_weights"] != expected:
            raise ValueError("unexpected cohort mix")
    if fit["warnings"]:
        raise ValueError("event comparison has warnings")
    pre = [shared[k] for k in (-4, -3, -2)]
    sensitivity = bounds.compute_honest_did_bounds(
        [r["estimate"] for r in pre], shared[1]["estimate"], shared[1]["standard_error"],
        se_pre=max(r["standard_error"] for r in pre), m_grid=(0, 1, 2, 17),
        method="relative_magnitudes", post_horizon=2)
    if sensitivity.get("epistemic_class") != "partial_id_bound":
        raise ValueError("unexpected sensitivity classification")
    grid = [dict(m=r["m"], lower=r["identified_set_lb"], upper=r["identified_set_ub"],
                 epistemic_class=sensitivity["epistemic_class"]) for r in sensitivity["grid"]]
    events = [dict(event=k, contrast=shared[k]["estimate"], estimate_status=shared[k]["estimate_status"])
              for k in sorted(shared)]
    return events, grid, fit["warnings"]


def _worst_case(rows):
    if fingerprint(rows) != SCREENED:
        raise ValueError("invalid binary support")
    # A separate bounded binary comparison, at t=7, for early and clean
    # never-assigned units. Mask the first of each block of four replicates.
    def group(k):
        sample = [r for r in rows if r["time"] == 7 and r["cohort"] == k]
        observed = [r["value"] for r in sample if r["unit_id"] % 4 != 1]
        return fmean(observed), 1 - len(observed) / len(sample), len(sample)

    treated, missing_t, nt = group(6)
    control, missing_c, nc = group(0)
    return bounds.compute_manski_bounds(treated, control, treated_share=nt / (nt + nc),
                                        y_min=0., y_max=1., p_missing_treated=missing_t,
                                        p_missing_control=missing_c)


def run():
    rows = fixture()
    if fingerprint(rows) != DESIGN:
        raise ValueError("only the fixed synthetic shutdown example may run")
    metadata = binary.runtime_metadata()
    exposed = {r["unit_id"] for r in rows if r["cohort"]}
    excluded = {r["unit_id"] for r in rows if r["neighbour"] in exposed}
    screened = [r for r in rows if r["unit_id"] not in excluded]
    events, sensitivity, warnings_seen = _events(screened)
    return dict(slice_id="TRACK-23-PR-2", geography="Australia", synthetic=True, seed=SEED,
                epistemic_class="modelled_scenario", provider="moderndid==" + metadata["version"],
                design_sha256=DESIGN, screened_sha256=SCREENED,
                months=list(MONTHS), cohorts=[6, 8], rows=len(rows),
                removed_neighbours=len(excluded), retained_units=len({r["unit_id"] for r in screened}),
                screened=_curves(screened), all_controls=_curves(rows), shared_events=events,
                relative_magnitudes=sensitivity, worst_case=_worst_case(screened), warnings=warnings_seen,
                track_11_causal_status="not_estimable", track_11_economic_status="not_estimable",
                public_promotion_hold=True, publication_authorised=False, empirical_design_accepted=False,
                economic_model_accepted=False, care_approval=False, causal_effect=None, qaly_gain=None,
                icer=None, emails_sent=0, empirical_admission=False)

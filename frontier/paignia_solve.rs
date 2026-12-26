// SPDX-License-Identifier: Apache-2.0
//! Executed as a temporary example inside the pinned paignia-solve workspace.
use paignia_core::Bimatrix2;
use paignia_solve::{
    enclose_credal_nash, solve_correlated_equilibrium, CorrelatedEquilibriumConfig,
    CorrelatedEquilibriumStatus, InspectionRatio as Ratio,
};
use serde::Deserialize;
use serde_json::json;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Game<T> {
    row_payoffs: [[T; 2]; 2],
    column_payoffs: [[T; 2]; 2],
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Input {
    grid: u16,
    vertices: Vec<Game<[i64; 2]>>,
    representative: Game<f64>,
}

fn rational([n, d]: [i64; 2]) -> Ratio {
    Ratio::new(n, d).expect("invalid payoff fraction")
}

fn pair(q: Ratio) -> [i64; 2] {
    [q.numerator(), q.denominator()]
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let request: Input = serde_json::from_reader(std::io::stdin().lock())?;
    let vertices: Vec<_> = request
        .vertices
        .iter()
        .map(|g| Bimatrix2 {
            row_payoffs: g.row_payoffs.map(|r| r.map(rational)),
            column_payoffs: g.column_payoffs.map(|r| r.map(rational)),
        })
        .collect();
    let enclosure = enclose_credal_nash(&vertices, request.grid)?;
    let g = request.representative;
    let row = g.row_payoffs.map(|r| r.to_vec());
    let column = g.column_payoffs.map(|r| r.to_vec());
    let welfare: Vec<Vec<f64>> = row
        .iter()
        .zip(&column)
        .map(|(x, y)| x.iter().zip(y).map(|(a, b)| a + b).collect())
        .collect();
    let result = solve_correlated_equilibrium(
        &row,
        &column,
        &welfare,
        CorrelatedEquilibriumConfig::default(),
    )?;
    if result.status() != CorrelatedEquilibriumStatus::ApproximateOptimum {
        return Err("Paignia did not certify an approximate optimum".into());
    }
    let cand = result
        .accepted_candidate()
        .ok_or("missing accepted candidate")?;
    let p = &cand.primal;
    let d = &cand.certificate;
    if !(p.within_tolerance && d.within_tolerance) {
        return Err("Paignia primal or dual certificate rejected".into());
    }
    let evidence = json!({
        "shares": enclosure.first_action_shares.map(|b| [pair(b.lower), pair(b.upper)]),
        "payoffs": enclosure.payoffs.map(|b| [pair(b.lower), pair(b.upper)]),
        "gain": pair(enclosure.max_deviation_gain),
        "retained": enclosure.retained_cells, "total": enclosure.total_cells, "grid": enclosure.grid_divisions,
        "weights": cand.raw_joint_weights, "objective": [p.objective.lower, p.objective.upper],
        "mass_error": p.mass_error_upper, "negative": p.maximum_negative_weight,
        "gains": p.maximum_weighted_gain_upper, "stationarity": d.stationarity_error_upper,
        "gap": d.objective_gap_abs_upper, "dual_nonnegative": d.dual_inequalities_nonnegative,
    });
    println!("{evidence}");
    Ok(())
}

// SPDX-License-Identifier: Apache-2.0
//! Executed as a temporary example inside the pinned paignia-solve workspace.
use paignia_core::Bimatrix2;
use paignia_solve::{
    enclose_credal_nash, solve_correlated_equilibrium, CorrelatedEquilibriumConfig,
    CorrelatedEquilibriumStatus, InspectionRatio as Ratio,
};
use serde::Deserialize;
use serde_json::{json, Value};

type Error = Box<dyn std::error::Error>;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Game<T> {
    row_payoffs: [[T; 2]; 2],
    column_payoffs: [[T; 2]; 2],
}

#[derive(Deserialize)]
#[serde(tag = "operation", rename_all = "lowercase", deny_unknown_fields)]
enum Request {
    Enclose {
        grid: u16,
        vertices: Vec<Game<[i64; 2]>>,
    },
    Optimize {
        objective: String,
        game: Game<u64>,
    },
}

fn matrix(raw: [[[i64; 2]; 2]; 2]) -> Result<[[Ratio; 2]; 2], Error> {
    let ratio = |[n, d]: [i64; 2]| Ratio::new(n, d);
    let [[a, b], [c, d]] = raw;
    Ok([[ratio(a)?, ratio(b)?], [ratio(c)?, ratio(d)?]])
}

fn pair(q: Ratio) -> [i64; 2] {
    [q.numerator(), q.denominator()]
}

fn enclose(grid: u16, vertices: Vec<Game<[i64; 2]>>) -> Result<Value, Error> {
    let mut games = Vec::with_capacity(vertices.len());
    for vertex in vertices {
        games.push(Bimatrix2 {
            row_payoffs: matrix(vertex.row_payoffs)?,
            column_payoffs: matrix(vertex.column_payoffs)?,
        });
    }
    let enclosure = enclose_credal_nash(&games, grid)?;
    Ok(json!({
        "shares": enclosure.first_action_shares.map(|b| [pair(b.lower), pair(b.upper)]),
        "payoffs": enclosure.payoffs.map(|b| [pair(b.lower), pair(b.upper)]),
        "gain": pair(enclosure.max_deviation_gain),
        "retained": enclosure.retained_cells, "total": enclosure.total_cells, "grid": enclosure.grid_divisions,
    }))
}

fn numbers(words: [[u64; 2]; 2]) -> Vec<Vec<f64>> {
    let [a, b] = words;
    let decode = |r: [u64; 2]| r.map(f64::from_bits).to_vec();
    vec![decode(a), decode(b)]
}

fn optimize(game: Game<u64>, objective: &str) -> Result<Value, Error> {
    let row = numbers(game.row_payoffs);
    let column = numbers(game.column_payoffs);
    let target = match objective {
        "row_payoff" => row.clone(),
        "column_payoff" => column.clone(),
        "social_welfare" => row
            .iter()
            .zip(&column)
            .map(|(x, y)| x.iter().zip(y).map(|(a, b)| a + b).collect())
            .collect(),
        _ => return Err("unknown objective".into()),
    };
    let result = solve_correlated_equilibrium(
        &row,
        &column,
        &target,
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
    Ok(json!({
        "weights": cand.raw_joint_weights, "objective": [p.objective.lower, p.objective.upper],
        "mass_error": p.mass_error_upper, "negative": p.maximum_negative_weight,
        "gains": p.maximum_weighted_gain_upper, "stationarity": d.stationarity_error_upper,
        "gap": d.objective_gap_abs_upper, "dual_nonnegative": d.dual_inequalities_nonnegative,
        "mass_multiplier": cand.dual.mass, "nonnegativity": cand.dual.nonnegativity,
        "incentives": cand.dual.incentives,
    }))
}

fn main() -> Result<(), Error> {
    let request: Request = serde_json::from_reader(std::io::stdin().lock())?;
    let result = match request {
        Request::Enclose { grid, vertices } => enclose(grid, vertices)?,
        Request::Optimize { objective, game } => optimize(game, &objective)?,
    };
    println!("{result}");
    Ok(())
}

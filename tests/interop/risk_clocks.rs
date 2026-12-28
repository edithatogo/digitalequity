// SPDX-License-Identifier: Apache-2.0
//! Fixed clock comparison. No source, configuration, or event data are accepted.
#![forbid(unsafe_code)]

use kairo_ecs_arrow::{compute_sha256_hex, polars_interop::write_ipc_stream};
use kairo_ecs_core::Scheduler;
use kairo_ecs_des::{HazardInterruptionPolicy, SurvivalClock};
use kairo_ecs_rng::{CauseId, DeterministicStream, HazardRate, TieBreaker};
use kairo_ecs_types::{EventKind, StepOutcome};
use polars::prelude::*;
use std::io::{self, Read, Write};

fn ticks(time: f64) -> u32 {
    assert!(time.is_finite() && time >= 0.0);
    let tick = (4.0 * time).round() as u32;
    assert_eq!(f64::from(tick), 4.0 * time);
    tick
}

fn resolve(limits: [u32; 2], gap: u32, end: u32, rule: u32, reverse: u32) -> [u32; 5] {
    let (ties, priorities) = match rule {
        0 => (TieBreaker::LowestCauseId, [0, 0]),
        1 => (TieBreaker::HighestCauseId, [0, 0]),
        2 => (TieBreaker::ExplicitPriority, [4, 1]),
        3 => (TieBreaker::ExplicitPriority, [1, 4]),
        4 => (TieBreaker::ExplicitPriority, [4, 4]),
        _ => unreachable!(),
    };
    let mut clock =
        SurvivalClock::new(1, None, HazardInterruptionPolicy::RetainResidual, ties, 4.0);
    let mut scheduler = Scheduler::new();
    let mut stream = DeterministicStream::from_run_seed(42);
    for code in if reverse == 0 { [1u32, 2] } else { [2, 1] } {
        let i = (code - 1) as usize;
        let hazard = if code == 1 {
            HazardRate::Weibull {
                shape: 2.0,
                scale: 2.0,
            }
        } else {
            HazardRate::Constant { rate: 1.0 }
        };
        let cause = CauseId(code);
        clock.set_channel(cause, priorities[i], hazard, 0.0, &mut stream);
        // As in the upstream timing tests, supply an exact threshold.
        // The random variates are intentionally outside the comparison.
        clock.channels.get_mut(&cause).unwrap().target_threshold = f64::from(limits[i]) / 64.0;
    }
    let initial = ticks(clock.compute_earliest_event(0.0).unwrap().1);
    let cutoff = Some(f64::from(end) / 4.0);
    let mut scheduled = clock.reschedule(&mut scheduler, 0.0, cutoff, 0).unwrap();
    if gap > 0 {
        clock.pause(&mut scheduler, 0.25);
        assert!(!clock.is_active);
        assert!(clock.compute_earliest_event(0.25).is_none());
        assert_eq!(scheduler.stats().pending_events, 0);
        scheduled = clock
            .resume(&mut scheduler, f64::from(1 + gap) / 4.0, cutoff, 0)
            .unwrap();
    }
    let StepOutcome::Dispatched(event) = scheduler.step() else {
        panic!("missing dispatch")
    };
    let terminal = u32::try_from(event.at.ticks()).unwrap();
    let result = clock.on_event_dispatched().unwrap();
    assert_eq!(result, scheduled);
    assert_eq!(event.kind, EventKind::Custom(result.winning_cause.0));
    assert_eq!(scheduler.step(), StepOutcome::Empty);
    assert!(clock.on_event_dispatched().is_none());
    let observed = if result.is_censored {
        assert_eq!(terminal, end);
        assert_eq!(result.winning_cause, CauseId(u32::MAX));
        0
    } else {
        result.winning_cause.0
    };
    let (pending, next) = clock
        .compute_earliest_event(f64::from(terminal) / 4.0)
        .unwrap();
    [initial, terminal, observed, ticks(next), pending.0]
}

fn main() {
    assert_eq!(std::env::args_os().count(), 1);
    assert_eq!(io::stdin().read(&mut [0u8]).unwrap(), 0);
    assert_eq!(SurvivalClock::SEMANTICS_VERSION, "elapsed-active-age-v2");
    let mut columns: [Vec<u32>; 12] = std::array::from_fn(|_| Vec::new());
    let mut plan = String::new();
    for a in 2..=9u32 {
        for b in 2..=9u32 {
            for gap in [0, 2] {
                for end in [4, 8, 11] {
                    for rule in 0..=4 {
                        for reverse in 0..=1 {
                            let id = u32::try_from(columns[0].len()).unwrap();
                            let input = [id, a * a, 16 * b, gap, end, rule, reverse];
                            plan.push_str(&format!(
                                "{id} {} {} {gap} {end} {rule} {reverse}\n",
                                input[1], input[2]
                            ));
                            let result = resolve([input[1], input[2]], gap, end, rule, reverse);
                            for (column, value) in
                                columns.iter_mut().zip(input.into_iter().chain(result))
                            {
                                column.push(value);
                            }
                        }
                    }
                }
            }
        }
    }
    let [case_id, a_limit_64, b_limit_64, paused_ticks, deadline_tick, rule, reversed, initial_tick, terminal_tick, observed_cause, pending_tick, pending_cause] =
        columns;
    let mut frame = df!(
        "case_id" => case_id,
        "a_limit_64" => a_limit_64,
        "b_limit_64" => b_limit_64,
        "paused_ticks" => paused_ticks,
        "deadline_tick" => deadline_tick,
        "rule" => rule,
        "reversed" => reversed,
        "initial_tick" => initial_tick,
        "terminal_tick" => terminal_tick,
        "observed_cause" => observed_cause,
        "pending_tick" => pending_tick,
        "pending_cause" => pending_cause
    )
    .unwrap();
    assert_eq!(frame.shape(), (3840, 12));
    let mut reply = Vec::new();
    write_ipc_stream(&mut frame, &mut reply).unwrap();
    let manifest = serde_json::json!({
        "clock_semantics": SurvivalClock::SEMANTICS_VERSION,
        "direction": "reply",
        "epistemic_class": "modelled_scenario",
        "format": "arrow_ipc_stream",
        "ipc_sha256": compute_sha256_hex(&reply),
        "medallion_layer": "gold",
        "plan_sha256": compute_sha256_hex(plan.as_bytes()),
        "provider_revision": "9cae22be79cd1eb103263bc1796fd174d6974378",
        "public_promotion_hold": true,
        "publication_authorised": false,
        "rows": frame.height(),
        "schema_version": "dhe.kairos.clock.v1",
        "synthetic": true,
        "ticks_per_unit": 4,
    });
    let mut out = io::stdout().lock();
    writeln!(out, "{manifest}").unwrap();
    out.write_all(&reply).unwrap();
}

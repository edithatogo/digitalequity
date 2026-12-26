// SPDX-License-Identifier: Apache-2.0
//! Exercise a locked checkout of kairo-ecs-des on synthetic integer schedules.
use kairo_ecs_des::{DESContext, TrajectoryRequest, TrajectoryStep};
use kairo_ecs_types::{EventKind, SimTime};
use std::io::{self, BufRead};

fn main() {
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let mut fields = line.split_whitespace();
        let budget = fields.next().unwrap().parse::<u64>().unwrap();
        let mut request = TrajectoryRequest::new(budget);
        while let Some(time) = fields.next() {
            let priority = fields.next().unwrap().parse::<i32>().unwrap();
            let code = fields.next().unwrap().parse::<u32>().unwrap();
            request.push_step(TrajectoryStep::new(
                SimTime::from_ticks(time.parse::<u64>().unwrap().into()),
                priority,
                None,
                EventKind::custom(code),
            ));
        }
        let mut context = DESContext::new(42);
        let result = context.run_trajectory(request);
        print!(
            "{} {}",
            result.final_time().ticks(),
            result.scheduled().len()
        );
        for event in result.dispatched() {
            print!(
                " {} {} {}",
                event.at.ticks(),
                event.priority,
                event.kind.code()
            );
        }
        println!();
    }
}

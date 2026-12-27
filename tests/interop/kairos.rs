// SPDX-License-Identifier: Apache-2.0
//! Exercise a locked checkout of kairo-ecs-des on synthetic integer schedules.
use kairo_ecs_arrow::{
    compute_sha256_hex,
    polars_interop::{read_ipc_stream, write_ipc_stream},
};
use kairo_ecs_des::{DESContext, TrajectoryRequest, TrajectoryStep};
use kairo_ecs_types::{EventKind, SimTime};
use polars::prelude::*;
use std::io::{self, Cursor, Read, Write};

fn main() {
    // This fixed benchmark takes one reviewed manifest and stream. Check both
    // together before decoding, including the case boundaries and input order.
    let mut bytes = Vec::new();
    io::stdin().take(118422).read_to_end(&mut bytes).unwrap();
    assert_eq!(bytes.len(), 118421);
    assert_eq!(
        compute_sha256_hex(&bytes),
        "c9ac25022c8c3a18235260118786b7f48634a324df60047c58f2f24ad583e355"
    );
    let start = bytes.iter().position(|x| *x == b'\n').unwrap() + 1;
    let input = &bytes[start..];
    let table = read_ipc_stream(Cursor::new(input)).unwrap();
    assert_eq!(table.shape(), (3605, 6));
    let ids = table.column("case_id").unwrap().u32().unwrap();
    let positions = table.column("position").unwrap().u32().unwrap();
    let budgets = table.column("budget").unwrap().u64().unwrap();
    let ticks = table.column("tick").unwrap().u64().unwrap();
    let priorities = table.column("priority").unwrap().i32().unwrap();
    let codes = table.column("code").unwrap().u32().unwrap();

    let mut cases = vec![];
    let mut order = vec![];
    let mut totals = vec![];
    let mut end = vec![];
    let mut times = vec![];
    let mut ranks = vec![];
    let mut kinds = vec![];
    let mut i = 0;
    for case in 0..603u32 {
        assert_eq!(ids.get(i), Some(case));
        assert_eq!(positions.get(i), Some(0));
        let mut request = TrajectoryRequest::new(budgets.get(i).unwrap());
        let header = i;
        i += 1;
        while i < table.height() && ids.get(i) == Some(case) {
            assert_eq!(positions.get(i).unwrap() as usize, i - header);
            request.push_step(TrajectoryStep::new(
                SimTime::from_ticks(ticks.get(i).unwrap().into()),
                priorities.get(i).unwrap(),
                None,
                EventKind::custom(codes.get(i).unwrap()),
            ));
            i += 1;
        }
        let mut context = DESContext::new(42);
        let result = context.run_trajectory(request);
        cases.push(case);
        order.push(0u32);
        totals.push(Some(u32::try_from(result.scheduled().len()).unwrap()));
        end.push(Some(u64::try_from(result.final_time().ticks()).unwrap()));
        times.push(None);
        ranks.push(None);
        kinds.push(None);
        for (index, event) in result.dispatched().iter().enumerate() {
            cases.push(case);
            order.push(u32::try_from(index + 1).unwrap());
            totals.push(None);
            end.push(None);
            times.push(Some(u64::try_from(event.at.ticks()).unwrap()));
            ranks.push(Some(event.priority));
            kinds.push(Some(event.kind.code()));
        }
    }
    assert_eq!(i, table.height());
    let mut frame = df!(
        "case_id" => cases,
        "position" => order,
        "scheduled" => totals,
        "final_tick" => end,
        "tick" => times,
        "priority" => ranks,
        "code" => kinds
    )
    .unwrap();
    assert_eq!(frame.shape(), (2285, 7));
    let mut reply = Vec::new();
    write_ipc_stream(&mut frame, &mut reply).unwrap();
    let manifest = serde_json::json!({
        "cases": 603, "direction": "reply", "epistemic_class": "modelled_scenario",
        "format": "arrow_ipc_stream", "ipc_sha256": compute_sha256_hex(&reply),
        "medallion_layer": "gold", "provider_revision": "9cae22be79cd1eb103263bc1796fd174d6974378",
        "public_promotion_hold": true, "request_sha256": compute_sha256_hex(input),
        "rows": 2285, "schema_version": "dhe.kairos.schedule.v1"
    });
    let mut out = io::stdout().lock();
    writeln!(out, "{manifest}").unwrap();
    out.write_all(&reply).unwrap();
}

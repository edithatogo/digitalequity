// SPDX-License-Identifier: Apache-2.0
//! Exercise deterministic Kairos dispatch and separate staged usage on a fixed invented frame.
mod dispatch;

use kairo_ecs_arrow::{
    arrow_c_data::validate_v2_dataframe,
    compute_sha256, compute_sha256_hex,
    polars_interop::{read_ipc_stream, records_to_dataframe, write_ipc_stream},
    EventLogRecord, SCHEMA_VERSION_V2,
};
use kairo_ecs_des::{DESContext, StagedResourceRuntime, StagedUsageSource, STAGED_USAGE_VERSION};
use kairo_ecs_types::{EntityId, EventKind, ScheduleRequest, SimTime, StepOutcome};
use polars::prelude::*;
use std::io::{self, Cursor, Read};
use std::num::NonZeroU128;

fn draw(key: &str, name: &str) -> u64 {
    let bytes = compute_sha256(format!("{key}:{name}").as_bytes());
    u32::from_be_bytes(bytes[..4].try_into().unwrap()).into()
}

fn trigger(key: &str, name: &str, percent: u64) -> bool {
    draw(key, name) * 100 < (percent << 32)
}

fn enqueue(context: &mut DESContext, cell: u64, stage: u32, priority: i32) {
    context.scheduler.schedule(ScheduleRequest {
        at: SimTime::from_ticks(0),
        priority,
        entity: Some(EntityId::new(cell, 0)),
        kind: EventKind::custom(stage),
    });
}

// The occupancy clock is local to a single synthetic usage line. It is not a storm timeline.
fn committed(run: &str, branch: String, count: u64, ticks: u64) -> u64 {
    let source = StagedUsageSource {
        run: run.into(),
        scenario: "weighted-cells".into(),
        branch,
        engine_revision: "9cae22be79cd1eb103263bc1796fd174d6974378".into(),
        model_revision: "0.2.0-draft".into(),
        rng_revision: "sha256-prefix-v1".into(),
        time_unit: "tick".into(),
        ticks_per_time_unit: NonZeroU128::new(1).unwrap(),
    };
    let mut runtime = StagedResourceRuntime::new_with_usage(source.clone()).unwrap();
    let actor = runtime.spawn_actor().unwrap();
    let resource = runtime
        .create_resource_with_unit(count, "household")
        .unwrap();
    let zero = SimTime::from_ticks(0);
    let end = SimTime::from_ticks(ticks.into());
    let request = runtime
        .submit_quantity(resource, actor, zero, count)
        .unwrap();
    assert_eq!(runtime.run_for(1).unwrap(), 1);
    let lease = runtime.request(request).unwrap().lease.unwrap();
    runtime.release(lease, end).unwrap();
    assert_eq!(runtime.run_for(1).unwrap(), 1);
    let window = runtime.committed_usage(resource, zero, end).unwrap();
    assert_eq!(window.version, STAGED_USAGE_VERSION);
    assert_eq!(window.source, source);
    assert_eq!(window.quantity_unit, "household");
    assert_eq!(window.occupancy.len(), 1);
    let slice = &window.occupancy[0];
    assert_eq!(slice.actor, actor.entity_id());
    assert_eq!(slice.request, request.entity_id());
    assert_eq!(slice.quantity, count);
    assert_eq!(slice.admission.at, zero);
    assert_eq!(slice.release.unwrap().at, end);
    assert_eq!((slice.start, slice.end), (zero, end));
    window.occupied_unit_ticks.try_into().unwrap()
}

const INVALID: &str = "unverified occupancy";

fn main() -> Result<(), &'static str> {
    if std::env::args_os().len() != 2 {
        return Err(INVALID);
    }
    let usage_file = std::env::args_os().nth(1).ok_or(INVALID)?;
    let mut input = Vec::new();
    io::stdin()
        .take(65_537)
        .read_to_end(&mut input)
        .map_err(|_| INVALID)?;
    let end = input.iter().position(|&b| b == b'\n').ok_or(INVALID)?;
    let request = compute_sha256_hex(&input[..end]);
    // Rows are shared between scenarios. The reviewed header identifies
    // the exact seed, original run and publication decision before use.
    let (seed, run) = match request.as_str() {
        "5c36c9d069b384e1248843da04e4e51d86e833cf288e81ae0e8dc028d79c6744" => (
            1_u64,
            "a0ddccd477918b96338769f708931055ec3c4f2f49f5ab96d2cfa03765dae302",
        ),
        "2b29f1b3285587009b4790b6dda3f841b1344e2b5d61caa11d51bb6642800f8a" => (
            42_u64,
            "92861f888b0d94a8d0be17e2595664e148d2f5a3599039833c66033aa6872331",
        ),
        "c83e6cf2334b7b17db44bf40ab25ba664ff2d91cefbf76a561ce3b5ed80bf1f0" => (
            20231213_u64,
            "eb49e0952cbb417b7cb73d283dabf4f5557f8e41bdc9cde29a09ce8cddeaecbf",
        ),
        "4d5d515fdfb44e9965afa732688220ae54745c2ab9211f737c885a360bb6347f" => (
            20241028_u64,
            "d3b44f67a9441acac01371ab6fdb0db14db9e0c8924acdd94dbb3b2189eacf03",
        ),
        _ => return Err(INVALID),
    };
    let bytes = &input[end + 1..];
    if bytes.len() != 8528
        || compute_sha256_hex(bytes)
            != "5f3b28b6fcc97c44fe594e0d52433485bfa2767fd3567d7096d3723daf18d0e7"
    {
        return Err(INVALID);
    }
    let cells = read_ipc_stream(Cursor::new(bytes)).unwrap();
    assert_eq!(cells.shape(), (240, 2));
    let ids = cells.column("household_id").unwrap().str().unwrap();
    let weights = cells.column("household_count").unwrap().u64().unwrap();
    let mut context = DESContext::new(seed);
    let mut delayed = vec![false; cells.height()];
    for i in 0..cells.height() {
        if weights.get(i).unwrap() == 0 {
            continue;
        }
        let key = format!("{seed}:{}", ids.get(i).unwrap());
        for (stage, name, percent) in [
            (1, "wind", 18),
            (2, "flood", 12),
            (3, "power", 30),
            (5, "tower", 40),
            (6, "road", 25),
        ] {
            if trigger(&key, name, percent) {
                enqueue(&mut context, i as u64, stage, 0);
            }
        }
    }

    let mut log = vec![];
    let mut references = Vec::new();
    let mut values = Vec::new();
    let mut units = Vec::new();
    let mut durations = Vec::new();
    while let StepOutcome::Dispatched(event) = context.step() {
        let cell = event.entity.unwrap().index;
        let index = cell as usize;
        let count = weights.get(index).unwrap();
        let key = format!("{seed}:{}", ids.get(index).unwrap());
        let stage = event.kind.code();
        let mut record = EventLogRecord::dispatched(run, event);
        if stage == 3 && trigger(&key, "battery", 55) {
            enqueue(&mut context, cell, 4, 1);
        }
        if matches!(stage, 3 | 6) && !delayed[index] {
            enqueue(&mut context, cell, 7, 1);
            delayed[index] = true;
        }
        if stage == 7 && trigger(&key, "ed", 20) {
            enqueue(&mut context, cell, 8, 2);
        }
        if matches!(stage, 3 | 4 | 7 | 8) {
            let reference = format!("cell-{cell}-stage-{stage}");
            if stage == 8 {
                values.push(count);
                units.push("presentation");
                durations.push(None);
            } else {
                let ticks = if stage == 7 {
                    1 + ((draw(&key, "retrieval") * 48) >> 32)
                } else {
                    let power = 1 + ((draw(&key, "power:duration") * 72) >> 32);
                    if stage == 3 {
                        power
                    } else {
                        (power / 2).max(1)
                    }
                };
                values.push(committed(run, reference.clone(), count, ticks));
                units.push("household_ticks");
                durations.push(Some(ticks));
            }
            record.payload_ref = Some(reference.clone());
            references.push(reference);
        }
        record.validate().unwrap();
        record.schema_version = SCHEMA_VERSION_V2;
        log.push(record);
    }
    let mut events = records_to_dataframe(&log).unwrap();
    validate_v2_dataframe(&events).unwrap();
    let mut usage = df!(
        "payload_ref" => references,
        "quantity" => values,
        "unit" => units,
        "duration" => durations
    )
    .unwrap();
    let file = std::fs::File::create_new(usage_file).unwrap();
    let mut bytes = Vec::new();
    write_ipc_stream(&mut usage, &mut bytes).unwrap();
    dispatch::write(
        file,
        &request,
        "dhe.unpriced_usage.v1",
        usage.height(),
        &bytes,
    )
    .unwrap();
    bytes.clear();
    write_ipc_stream(&mut events, &mut bytes).unwrap();
    dispatch::write(
        io::stdout().lock(),
        &request,
        "kairo_ecs.event_log.v2",
        events.height(),
        &bytes,
    )
    .unwrap();
    Ok(())
}

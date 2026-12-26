// SPDX-License-Identifier: Apache-2.0
//! Run the fixed, unheld three-hour diary on the provider's discrete-event scheduler.
use kairo_ecs_arrow::{
    arrow_c_data::validate_v2_dataframe,
    polars_interop::{
        dataframe_to_records, read_ipc_stream, records_to_dataframe, write_ipc_stream,
    },
    EventLogRecord, SCHEMA_VERSION_V2,
};
use kairo_ecs_des::{DESContext, TrajectoryRequest, TrajectoryStep};
use kairo_ecs_types::{EntityId, EventKind, SimTime};
use std::io::{self, Cursor, Read};

fn main() {
    let run_id = std::env::args().nth(1).unwrap();
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input).unwrap();
    let diary = read_ipc_stream(Cursor::new(input)).unwrap();
    assert_eq!(diary.shape(), (300, 4));
    let agents = diary.column("agent_id").unwrap().u64().unwrap();
    let steps = diary.column("step").unwrap().u64().unwrap();
    let codes = diary.column("location_code").unwrap().u32().unwrap();
    let places = diary.column("location_id").unwrap().str().unwrap();

    let mut request = TrajectoryRequest::new(300);
    for i in 0..diary.height() {
        let agent = agents.get(i).unwrap();
        let time = steps.get(i).unwrap();
        let code = codes.get(i).unwrap();
        assert_eq!((agent, time), ((i / 3) as u64, (i % 3) as u64));
        assert!((1..=4).contains(&code));
        request.push_step(TrajectoryStep::new(
            SimTime::from_ticks(time.into()),
            0,
            Some(EntityId::new(agent, 0)),
            EventKind::custom(code),
        ));
    }

    let events = DESContext::new(42).run_trajectory(request);
    assert_eq!(events.scheduled().len(), 300);
    assert_eq!(events.dispatched().len(), 300);
    assert_eq!(events.final_time().ticks(), 2);
    let mut records = Vec::new();
    for event in events.dispatched() {
        let mut record = EventLogRecord::dispatched(&run_id, *event);
        record.payload_ref = Some(places.get(record.sequence as usize).unwrap().to_owned());
        record.validate().unwrap();
        // dispatched() builds the legacy record. The native columnar writer requires v2.
        record.schema_version = SCHEMA_VERSION_V2;
        records.push(record);
    }
    let mut frame = records_to_dataframe(&records).unwrap();
    validate_v2_dataframe(&frame).unwrap();
    assert_eq!(dataframe_to_records(&frame).unwrap(), records);
    write_ipc_stream(&mut frame, io::stdout().lock()).unwrap();
}

// SPDX-License-Identifier: Apache-2.0
//! Two fixed gross-information designs, linked to locked Voiage and Arrow libraries.
use polars_arrow::{
    array::{ArrayRef, Int64Array, Utf8Array},
    datatypes::{ArrowDataType, ArrowSchema, Field},
    io::ipc::{read, write},
    record_batch::RecordBatch,
};
use serde_json::json;
use sha2::{Digest, Sha256};
use std::{
    io::{self, Cursor, Read, Write},
    num::NonZeroUsize,
    sync::Arc,
};
use voiage_domain::{Identifier, SampleMatrix};
use voiage_numerics::{sequential_evsi, ObservationChannel, SequentialEvsi};

const INPUT: &str = "6c88cce1ed3436e11b2ec407ecf945c2476d3b6ab9a819bbd8017a0340a2abf3";
const ENSEMBLE: &str = "da0ea384417dd502d702e8021180dcc1e63d094209cb70c6b19c02ebe2470d43";
const INVALID: &str = "unverified information study";

fn digest(raw: &[u8]) -> String {
    Sha256::digest(raw)
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect()
}

fn header(study: &str, reply: bool, rows: usize, body: &[u8]) -> Vec<u8> {
    serde_json::to_vec(&json!({
        "direction": if reply {"reply"} else {"request"},
        "epistemic_class":"modelled_scenario",
        "format":"arrow_ipc_stream",
        "ipc_sha256":digest(body),
        "lock_sha256":"5bf270afe06ef21ba55ed6f57f2916231bc7e6ee883099c16933c924eb8ff6c4",
        "medallion_layer":"gold",
        "provider_revision":"e69341fa6e38c41a9f7fa4b8ea094c699041c24d",
        "public_promotion_hold":true,
        "request_sha256":study,
        "rows":rows,
        "schema_version":"dhe.voiage.sequential.v1",
    }))
    .unwrap()
}

// Full IPC identity is checked before opening either registered batch.
// Its field names, layout, state order and all integer cells are fixed.
fn request() -> Result<(RecordBatch, &'static str), &'static str> {
    if std::env::args_os().len() != 1 {
        return Err(INVALID);
    }
    let mut raw = Vec::new();
    io::stdin()
        .take(65_537)
        .read_to_end(&mut raw)
        .map_err(|_| INVALID)?;
    let end = raw.iter().position(|&b| b == b'\n').ok_or(INVALID)?;
    let body = &raw[end + 1..];
    let (study, rows) = match digest(body).as_str() {
        INPUT => (INPUT, 8),
        ENSEMBLE => (ENSEMBLE, 32),
        _ => return Err(INVALID),
    };
    if raw.len() > 65_536 || raw[..end] != header(study, false, rows, body) {
        return Err(INVALID);
    }
    let mut cursor = Cursor::new(body);
    let meta = read::read_stream_metadata(&mut cursor).unwrap();
    let mut reader = read::StreamReader::new(&mut cursor, meta, None);
    let Some(Ok(read::StreamState::Some(batch))) = reader.next() else {
        return Err(INVALID);
    };
    let extra = reader.next().is_some() || !reader.is_finished();
    if extra || cursor.position() != body.len() as u64 {
        return Err(INVALID);
    }
    Ok((batch, study))
}

fn field(name: &str, dtype: ArrowDataType) -> Field {
    Field::new(name.into(), dtype, false)
}

fn main() -> Result<(), &'static str> {
    let (batch, study) = request()?;
    let (groups, width) = if study == INPUT { (2, 4) } else { (1, 32) };
    let cols: Vec<_> = batch
        .arrays()
        .iter()
        .map(|array| array.as_any().downcast_ref::<Int64Array>().unwrap())
        .collect();
    let schema = Arc::new(ArrowSchema::from_iter([
        field("study", ArrowDataType::Int64),
        field("prefix", ArrowDataType::Int64),
        field("branches", ArrowDataType::Int64),
        field("current", ArrowDataType::Utf8),
        field("expected", ArrowDataType::Utf8),
        field("evsi", ArrowDataType::Utf8),
    ]));
    let mut indices: [Vec<i64>; 3] = Default::default();
    let mut amounts: [Vec<String>; 3] = Default::default();
    for group in 0..groups {
        let states = group * width..(group + 1) * width;
        let value = |col: usize, i: usize| cols[col].value(i) as f64;
        let matrix = |col: usize| -> SampleMatrix {
            states
                .clone()
                .map(|i| vec![value(col, i), value(col + 1, i)])
                .collect::<Vec<_>>()
                .try_into()
                .unwrap()
        };
        let prior: Vec<_> = states.clone().map(|i| value(2, i)).collect();
        let payoffs = matrix(3);
        let stages: Vec<_> = (0..2)
            .map(|i| {
                let names = ["low", "high"]
                    .map(|v| Identifier::new(v).unwrap())
                    .to_vec();
                vec![ObservationChannel::from_weights(
                    Identifier::new(format!("observation{i}")).unwrap(),
                    names,
                    &matrix(5 + 2 * i),
                )
                .unwrap()]
            })
            .collect();
        for prefix in 0..=stages.len() {
            let SequentialEvsi::Complete {
                current_value,
                expected_value,
                evsi,
                branches_examined,
            } = sequential_evsi(
                &prior,
                &payoffs,
                &stages[..prefix],
                NonZeroUsize::new(64).unwrap(),
            )
            .unwrap()
            else {
                return Err("outcome budget exhausted");
            };
            for (output, item) in indices.iter_mut().zip([group, prefix, branches_examined]) {
                output.push(item as i64);
            }
            amounts[0].push(current_value.to_string());
            amounts[1].push(expected_value.to_string());
            amounts[2].push(evsi.to_string());
        }
    }
    let mut columns: Vec<ArrayRef> = indices
        .into_iter()
        .map(|col| Int64Array::from_vec(col).boxed())
        .collect();
    columns.extend(
        amounts
            .into_iter()
            .map(|col| Utf8Array::<i32>::from_slice(col).boxed()),
    );
    let answer = RecordBatch::new(3 * groups, schema.clone(), columns);
    let options = write::WriteOptions { compression: None };
    let mut writer = write::StreamWriter::new(Vec::new(), options);
    writer.start(&schema, None).unwrap();
    writer.write(&answer, None).unwrap();
    writer.finish().unwrap();
    let bytes = writer.into_inner();
    let mut out = io::stdout().lock();
    out.write_all(&header(study, true, 3 * groups, &bytes))
        .unwrap();
    out.write_all(b"\n").unwrap();
    out.write_all(&bytes).unwrap();
    Ok(())
}

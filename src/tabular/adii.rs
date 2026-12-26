//! Track 21. A fixed, descriptive panel at the report's own geography.
use super::write_ipc;
use crate::runtime::sha256_bytes;
use anyhow::{Context, Result, ensure};
use polars_arrow::{datatypes::ArrowDataType, io::ipc::read as ipc};
use polars_core::prelude::*;
use serde_json::{Value, json};
use std::{fs, io::Cursor, path::Path};

const AREAS: [&str; 11] = [
    "AUS", "CAPITAL", "REST", "NSW", "VIC", "QLD", "SA", "WA", "TAS", "NT", "ACT",
];
const METRICS: [&str; 4] = ["adii", "access", "affordability", "digital_ability"];
const ROWS: usize = AREAS.len() * METRICS.len();
const SUPPORT: [(&str, &str); 7] = [
    ("unit", "index_points_0_to_100"),
    ("reference_year", "2024"),
    ("publication_year", "2025"),
    ("source_locator", "Figure 1, page 12"),
    ("support", "published_small_area_estimate_aggregate"),
    ("uncertainty", "not_provided_in_figure"),
    ("status", "published_estimate"),
];

fn read_panel(bytes: &[u8]) -> Result<DataFrame> {
    let mut file = Cursor::new(bytes);
    let meta = ipc::read_file_metadata(&mut file)?;
    let names = ["geography_code", "metric", "value"]
        .into_iter()
        .chain(SUPPORT.iter().map(|pair| pair.0));
    // The name-indexed schema collapses duplicate names. Check the physical
    // fields before handing a batch to Polars.
    ensure!(
        meta.schema.len() == 10 && meta.ipc_schema.fields.len() == 10,
        "wrong or duplicate ADII columns"
    );
    for (field, expected) in meta.schema.iter_values().zip(names) {
        ensure!(field.name.as_str() == expected, "unexpected ADII column");
        let kind = if expected == "value" {
            &ArrowDataType::Float64
        } else {
            &ArrowDataType::Utf8
        };
        ensure!(&field.dtype == kind, "wrong ADII column type");
    }
    let mut frames = ipc::FileReader::new(file, meta, None, None);
    let mut panel = DataFrame::from(frames.next().context("missing ADII panel")??);
    for frame in frames {
        panel.vstack_mut(&DataFrame::from(frame?))?;
        ensure!(panel.height() <= ROWS, "oversized ADII panel");
    }
    ensure!(panel.height() == ROWS, "wrong report support");
    Ok(panel)
}

fn gaps(panel: &DataFrame) -> Result<Vec<f64>> {
    let area = panel.column("geography_code")?.str()?;
    let metric = panel.column("metric")?.str()?;
    let values = panel.column("value")?.f64()?;
    for (key, expected) in SUPPORT {
        let support = panel.column(key)?.str()?;
        ensure!(
            (0..ROWS).all(|i| support.get(i) == Some(expected)),
            "incompatible {key}"
        );
    }
    let mut baseline = [0_i32; METRICS.len()];
    let mut result = Vec::with_capacity(ROWS);
    for row in 0..ROWS {
        let i = row / METRICS.len();
        let j = row % METRICS.len();
        ensure!(
            area.get(row) == Some(AREAS[i]) && metric.get(row) == Some(METRICS[j]),
            "report geography or metric missing, repeated or out of order"
        );
        let value = values.get(row).context("missing score")?;
        let tenths = (value * 10.0).round();
        ensure!(
            (0.0..=100.0).contains(&value) && tenths / 10.0 == value,
            "invalid score"
        );
        let units = tenths as i32;
        if i == 0 {
            baseline[j] = units;
        }
        result.push(f64::from(units - baseline[j]) / 10.0);
    }
    Ok(result)
}

fn external_parent(path: &Path) -> Result<&Path> {
    let parent = path.parent().context("missing IPC parent")?;
    ensure!(
        path.is_absolute() && fs::canonicalize(parent)? == parent,
        "use an absolute, unlinked IPC directory"
    );
    for directory in parent.ancestors() {
        match fs::symlink_metadata(directory.join(".git")) {
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => (),
            Ok(_) => anyhow::bail!("IPC files must stay outside Git"),
            Err(e) => return Err(e.into()),
        }
    }
    Ok(parent)
}

/// Validate the entire fixed Silver panel before creating a new Gold IPC file.
/// This checks an input digest. Source authenticity and rights are separate.
pub fn transform(input: &Path, expected: &str, output: &Path) -> Result<Value> {
    external_parent(input)?;
    let parent = external_parent(output)?;
    ensure!(
        fs::symlink_metadata(input)?.is_file(),
        "expected a regular IPC file"
    );
    ensure!(
        fs::metadata(input)?.len() <= 2_000_000,
        "unexpected IPC size"
    );
    let raw = fs::read(input)?;
    let digest = sha256_bytes(&raw);
    ensure!(digest == expected, "Silver IPC digest mismatch");
    let mut panel = read_panel(&raw)?;
    let gold = gaps(&panel)?;
    panel.with_column(Column::new("gap_from_national_points".into(), gold))?;
    let staged = tempfile::NamedTempFile::new_in(parent)?;
    let hash = write_ipc(&panel, staged.path())?;
    staged.persist_noclobber(output)?;
    Ok(json!({
        "status":"passed", "schema_version":1, "rows":ROWS,
        "input_sha256":digest, "gold_ipc_sha256":hash,
        "causal_status":"not_estimable", "fnq_estimate":null,
        "care_promotion":false, "scientific_admission_granted":false,
        "publication_authorised":false,
    }))
}

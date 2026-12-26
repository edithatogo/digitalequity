//! Optional Rust Polars/Arrow tabular analytics and provenance-preserving I/O.
//!
//! Enabled via `--features tabular`, mirroring `edithatogo/innovate`'s
//! `polars-core` + `polars-arrow` dependency boundary (keeping `object_store`
//! and legacy `quick-xml` out of the lockfile). Preserves null/suppressed
//! values without coercing missing entries to zero, and binds every summary to
//! the exact SHA-256 digest of the inspected file.

pub mod adii;

use crate::runtime::sha256_file;
use polars_arrow::io::ipc::{read as ipc_read, write as ipc_write};
use polars_core::prelude::*;
use serde::{Deserialize, Serialize};
use std::path::Path;
use thiserror::Error;

#[derive(Debug, Error)]
pub enum TabularError {
    #[error("polars operation failed: {0}")]
    Polars(#[from] PolarsError),
    #[error("i/o error: {0}")]
    Io(#[from] std::io::Error),
    #[error("provenance error: {0}")]
    Provenance(String),
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ColumnSummary {
    pub name: String,
    pub dtype: String,
    pub null_count: usize,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct TableSummary {
    pub format: String,
    pub sha256: String,
    pub row_count: usize,
    pub column_count: usize,
    pub columns: Vec<ColumnSummary>,
}

/// Summarise a Polars `DataFrame` without altering or imputing null/suppressed values.
pub fn summarize_dataframe(df: &DataFrame, format: &str, sha256: String) -> TableSummary {
    let columns = df
        .columns()
        .iter()
        .map(|col| ColumnSummary {
            name: col.name().to_string(),
            dtype: col.dtype().to_string(),
            null_count: col.null_count(),
        })
        .collect();
    TableSummary {
        format: format.to_owned(),
        sha256,
        row_count: df.height(),
        column_count: df.width(),
        columns,
    }
}

/// Write a Polars `DataFrame` deterministically to Arrow IPC and return its SHA-256 digest.
pub fn write_ipc(df: &DataFrame, path: &Path) -> Result<String, TabularError> {
    let mut owned = df.clone();
    owned.align_chunks_par();
    let schema = owned.schema().to_arrow(CompatLevel::newest());
    let file = std::fs::File::create(path)?;
    let mut writer = ipc_write::FileWriter::try_new(
        file,
        schema.into(),
        None,
        ipc_write::WriteOptions { compression: None },
    )?;
    for chunk in owned.iter_chunks(CompatLevel::newest(), false) {
        writer.write(&chunk, None)?;
    }
    writer.finish()?;
    let sha256 = sha256_file(path).map_err(|e| TabularError::Provenance(e.to_string()))?;
    tracing::info!(format = "ipc", rows = owned.height(), "dhe.tabular.write");
    Ok(sha256)
}

/// Read an Arrow IPC file offline into a Polars `DataFrame` and return a provenance-bound summary.
pub fn inspect_ipc(path: &Path) -> Result<TableSummary, TabularError> {
    let sha256 = sha256_file(path).map_err(|e| TabularError::Provenance(e.to_string()))?;
    let mut file = std::fs::File::open(path)?;
    let metadata = ipc_read::read_file_metadata(&mut file)?;
    let schema = metadata.schema.clone();
    let reader = ipc_read::FileReader::new(file, metadata, None, None);
    let mut frames = Vec::new();
    for maybe_chunk in reader {
        let chunk = maybe_chunk?;
        let df = DataFrame::from(chunk);
        frames.push(df);
    }
    let summary = if frames.is_empty() {
        let columns = schema
            .iter_values()
            .map(|field| ColumnSummary {
                name: field.name.to_string(),
                dtype: DataType::from_arrow_field(field).to_string(),
                null_count: 0,
            })
            .collect::<Vec<_>>();
        TableSummary {
            format: "ipc".to_owned(),
            sha256,
            row_count: 0,
            column_count: columns.len(),
            columns,
        }
    } else {
        let mut iter = frames.into_iter();
        let mut acc = iter.next().unwrap();
        for next in iter {
            acc.vstack_mut(&next)?;
        }
        summarize_dataframe(&acc, "ipc", sha256)
    };
    tracing::info!(
        format = "ipc",
        rows = summary.row_count,
        cols = summary.column_count,
        "dhe.tabular.inspect"
    );
    Ok(summary)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn ipc_roundtrip_preserves_nulls_and_provenance() {
        let dir = tempfile::tempdir().unwrap();
        let ipc_path = dir.path().join("sa3.arrow");

        let df = DataFrame::new_infer_height(vec![
            Column::new("sa3_code".into(), ["31501", "31502", "31503"]),
            Column::new(
                "rate_per_100k".into(),
                [Some(42.5_f64), None, Some(18.0_f64)],
            ),
            Column::new(
                "suppression_status".into(),
                [Some("observed"), Some("suppressed"), Some("observed")],
            ),
        ])
        .unwrap();

        let ipc_hash = write_ipc(&df, &ipc_path).unwrap();
        assert_eq!(ipc_hash.len(), 64);

        let summary = inspect_ipc(&ipc_path).unwrap();
        assert_eq!(summary.sha256, ipc_hash);
        assert_eq!(summary.row_count, 3);
        assert_eq!(summary.column_count, 3);
        assert_eq!(summary.columns[1].null_count, 1);
    }

    #[test]
    fn schema_only_ipc_preserves_columns() {
        let dir = tempfile::tempdir().unwrap();
        let ipc_path = dir.path().join("empty_sa3.arrow");
        let df = DataFrame::new_infer_height(vec![
            Column::new("sa3_code".into(), Vec::<&str>::new()),
            Column::new("rate_per_100k".into(), Vec::<Option<f64>>::new()),
        ])
        .unwrap();

        let ipc_hash = write_ipc(&df, &ipc_path).unwrap();
        let summary = inspect_ipc(&ipc_path).unwrap();
        assert_eq!(summary.sha256, ipc_hash);
        assert_eq!(summary.row_count, 0);
        assert_eq!(summary.column_count, 2);
        assert_eq!(summary.columns[0].name, "sa3_code");
        assert_eq!(summary.columns[1].name, "rate_per_100k");
        assert_eq!(summary.columns[1].null_count, 0);
    }
}

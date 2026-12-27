// SPDX-License-Identifier: Apache-2.0
//! One canonical header and the unmodified Arrow IPC stream per response.
use kairo_ecs_arrow::compute_sha256_hex;
use std::io::{self, Write};

pub fn write(
    mut output: impl Write,
    request: &str,
    schema: &str,
    rows: usize,
    raw: &[u8],
) -> io::Result<()> {
    let manifest = serde_json::json!({
        "epistemic_class": "modelled_scenario",
        "format": "arrow_ipc_stream",
        "ipc_sha256": compute_sha256_hex(raw),
        "medallion_layer": "gold",
        "output_schema": schema,
        "provider_revision": "9cae22be79cd1eb103263bc1796fd174d6974378",
        "public_promotion_hold": true,
        "publication_authorised": false,
        "request_sha256": request,
        "rows": rows,
        "schema_version": "dhe.kairos.dispatch.v1",
    });
    writeln!(output, "{manifest}")?;
    output.write_all(raw)
}

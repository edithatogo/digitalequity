// SPDX-License-Identifier: Apache-2.0
//! Executed as a temporary example inside the pinned paignia-io workspace.
use paignia_io::{export_uogto_normal_form_value, UogtoNormalFormAnnotation};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let annotation: UogtoNormalFormAnnotation = serde_json::from_reader(std::io::stdin().lock())?;
    let doc = export_uogto_normal_form_value(&annotation)?;
    println!("{doc}");
    Ok(())
}

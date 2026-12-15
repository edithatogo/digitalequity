//! First MMM2023 mapping and a narrow, licensed native-support table boundary.
use crate::{
    contracts,
    geography::{codes, text_parameter},
    runtime::Context,
};
use anyhow::{Context as _, Result, bail, ensure};
use serde_json::{Value, json};
use std::collections::{BTreeMap, BTreeSet};

fn mmm_code(value: &Value) -> Result<&str> {
    let code = value.as_str().context("MMM class must be source TEXT")?;
    ensure!(
        ["1", "2", "3", "4", "5", "6", "7"].contains(&code),
        "MMM code must be 1..7"
    );
    Ok(code)
}
fn native_support(row: &Value, native_area_type: &str, geography_version: &str) -> Result<()> {
    ensure!(
        row["area_type"] == native_area_type,
        "local table would change the source's native geographic support"
    );
    ensure!(
        row["geography_version"] == geography_version,
        "local table geography vintage differs from its declared support"
    );
    Ok(())
}
fn receipt_support(receipt: &Value, native_area_type: &str, geography_version: &str) -> Result<()> {
    ensure!(
        receipt["native_geography"] == format!("{native_area_type}:{geography_version}"),
        "native support parameters must equal receipt.native_geography (type:version); caller relabelling is prohibited"
    );
    Ok(())
}
fn class_weights(rows: &[Value]) -> Result<()> {
    let mut groups: BTreeMap<String, (f64, bool)> = BTreeMap::new();
    let fields = json!([
        "area_type",
        "area_code",
        "geography_version",
        "classification_id",
        "classification_version"
    ]);
    for row in rows {
        let group = groups
            .entry(contracts::key(row, &fields))
            .or_insert((0.0, false));
        if row["class_code"] == "__unknown__" {
            group.1 = true;
        }
        if let Some(w) = row["assigned_weight"].as_f64() {
            group.0 += w;
        }
    }
    for (key, (weight, unknown)) in groups {
        ensure!(
            weight <= 1.0 + 1e-8,
            "classification weights overlap for {key}"
        );
        ensure!(
            unknown || (weight - 1.0).abs() <= 1e-8,
            "classification fractions must conserve known support; include an explicit unknown class for uncovered support"
        );
    }
    Ok(())
}
fn mmm(ctx: &mut Context) -> Result<Value> {
    let asset = ctx.asset("classification")?.clone();
    let p = ctx.job.parameters.clone();
    ensure!(
        text_parameter(&p, "native_area_type")? == "SA1"
            && text_parameter(&p, "geography_version")? == "ASGS2021",
        "MMM2023 layer2 is an ASGS2021 SA1 allocation, not a 2023 statistical geography"
    );
    ensure!(
        text_parameter(&p, "classification_version")? == "MMM2023",
        "first adapter qualifies MMM2023 only"
    );
    receipt_support(&asset.receipt, "SA1", "ASGS2021")?;
    let selected = codes(&p, "area_codes")?;
    let value = contracts::read_json(&asset.path)?;
    ensure!(
        value.get("error").is_none(),
        "ArcGIS source is an error response"
    );
    if let Some(flag) = value.get("exceededTransferLimit") {
        ensure!(
            flag.is_boolean(),
            "ArcGIS transfer-limit flag must be boolean"
        );
    }
    ensure!(
        value["exceededTransferLimit"] != true,
        "ArcGIS response is truncated; acquire all bounded pages before admission"
    );
    let features = value["features"]
        .as_array()
        .context("MMM source requires an ArcGIS feature array")?;
    let mut seen = BTreeSet::new();
    let mut output = Vec::new();
    for feature in features {
        let attrs = &feature["attributes"];
        let code = attrs["SA1_CODE21"]
            .as_str()
            .context("MMM SA1_CODE21 must be TEXT")?;
        if !selected.contains(code) {
            continue;
        }
        ensure!(
            seen.insert(code.to_string()),
            "duplicate MMM SA1 allocation; fractional evidence is required for a split"
        );
        let class = mmm_code(&attrs["MMM_CODE23"])?;
        let label = attrs["MMM_NAME23"]
            .as_str()
            .filter(|s| !s.trim().is_empty())
            .context("MMM source class label absent")?;
        let mut row = ctx.row(
            "classification",
            asset.receipt["source_release_id"].as_str(),
        )?;
        row.extend(json!({"area_type":"SA1","area_code":code,"geography_version":"ASGS2021",
            "classification_id":"MMM","classification_version":"MMM2023","class_code":class,"class_label":label,
            "assignment_method":"official_SA1_allocation","assigned_weight":1.0,"assigned_weight_status":"observed","value_status":"observed"})
            .as_object().unwrap().clone());
        output.push(Value::Object(row));
    }
    ensure!(
        seen == selected,
        "one or more requested MMM SA1 codes are absent from the bounded source"
    );
    class_weights(&output)?;
    let n = output.len();
    ctx.write_table("classification", output)?;
    Ok(
        json!({"adapter":"official_mmm2023_sa1_layer2","rows":n,"geography_version":"ASGS2021","classification_version":"MMM2023",
        "source_support":"one official category per SA1; conflicting duplicates rejected",
        "provider_status":availability()}),
    )
}
fn availability() -> Value {
    // These descriptors are not analysis inputs or claims that optional provider
    // assets were acquired. Every future local file needs its own eligible receipt.
    json!([
        {"source":"PHN","status":"canonical_local_receipt_only","provider_adapter":"deferred",
            "url":"https://www.health.gov.au/resources/collections/primary-health-networks-phns-collection-of-concordance-files",
            "support_rule":"retain boundary/concordance version and split fractions; no forced hierarchy"},
        {"source":"PHA_PHIDU","status":"canonical_local_receipt_only","provider_adapter":"deferred",
            "url":"https://phidu.torrens.edu.au/help-and-information/help-guides-and-faq/geographical-structures",
            "terms":"per-asset CC BY-NC-SA 3.0 AU assessment and attribution required"},
        {"source":"ADII","status":"canonical_native_support_receipt_only","provider_adapter":"deferred",
            "url":"https://digitalinclusionindex.org.au/download-reports/",
            "terms":"per-asset CC BY-NC-SA 4.0 assessment required; no unsupported SA1 estimate"}
    ])
}
fn canonical(ctx: &mut Context) -> Result<Value> {
    let asset = ctx.asset("classification")?.clone();
    let p = ctx.job.parameters.clone();
    let native_type = text_parameter(&p, "native_area_type")?;
    let geography_version = text_parameter(&p, "geography_version")?;
    receipt_support(&asset.receipt, native_type, geography_version)?;
    let table = p["table"].as_str().unwrap_or("classification");
    ensure!(
        ["classification", "covariate"].contains(&table),
        "local classification receipt accepts classification or native-support covariate only"
    );
    let data = contracts::read_json(&asset.path)?;
    let raw = data
        .as_array()
        .context("canonical local-table asset must be a JSON row array")?;
    ensure!(
        !raw.is_empty() && raw.len() <= 100_000,
        "bounded nonempty local table required"
    );
    let mut output = Vec::new();
    for original in raw {
        let mut row = original.clone();
        ensure!(row.is_object(), "canonical local row must be an object");
        native_support(&row, native_type, geography_version)?;
        row["schema_version"] = json!("0.1.0");
        row["source_release_id"] = asset.receipt["source_release_id"].clone();
        row["run_id"] = json!(ctx.run_id);
        contracts::validate_row(table, &row)?;
        if table == "classification"
            && row["classification_id"] == "MMM"
            && row["class_code"] != "__unknown__"
        {
            mmm_code(&row["class_code"])?;
        }
        if table == "covariate" {
            ensure!(
                row["native_support"]
                    .as_str()
                    .is_some_and(|s| s.contains(native_type) && s.contains(geography_version)),
                "native survey support must name its geography and version; unsupported spatial disaggregation is rejected"
            );
        }
        output.push(row);
    }
    if table == "classification" {
        class_weights(&output)?;
    }
    let n = output.len();
    ctx.write_table(table, output)?;
    Ok(
        json!({"adapter":"canonical_local_classification_receipt","table":table,"rows":n,
        "native_area_type":native_type,"geography_version":geography_version,
        "support_rule":"no change of native support; explicit fractional classifications retained",
        "provider_status":availability()}),
    )
}
pub fn run(ctx: &mut Context) -> Result<Value> {
    match text_parameter(&ctx.job.parameters, "dataset")? {
        "mmm2023" => mmm(ctx),
        "canonical" => canonical(ctx),
        other => bail!("unsupported classification dataset {other}"),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn mmm_one_to_seven_and_eight_rejected() {
        for n in 1..=7 {
            assert!(mmm_code(&json!(n.to_string())).is_ok());
        }
        assert!(mmm_code(&json!("8")).is_err());
        assert!(mmm_code(&json!(2)).is_err());
    }
    #[test]
    fn native_support_cannot_be_relabelled_as_sa1() {
        assert!(
            native_support(
                &json!({"area_type":"SA2","geography_version":"ASGS2021"}),
                "SA2",
                "ASGS2021"
            )
            .is_ok()
        );
        assert!(
            native_support(
                &json!({"area_type":"SA1","geography_version":"ASGS2021"}),
                "SA2",
                "ASGS2021"
            )
            .is_err()
        );
        assert!(
            native_support(
                &json!({"area_type":"SA2","geography_version":"ASGS2026"}),
                "SA2",
                "ASGS2021"
            )
            .is_err()
        );
        let receipt = json!({"native_geography":"SA2:ASGS2021"});
        assert!(receipt_support(&receipt, "SA2", "ASGS2021").is_ok());
        assert!(receipt_support(&receipt, "SA1", "ASGS2021").is_err());
    }
    #[test]
    fn nonnested_fractions_are_retained_and_overlap_rejected() {
        let mut a = json!({"area_type":"SA1","area_code":"00123","geography_version":"ASGS2021","classification_id":"PHN","classification_version":"PHN2023","class_code":"north","assigned_weight":0.4});
        let mut b = a.clone();
        b["class_code"] = json!("south");
        b["assigned_weight"] = json!(0.6);
        class_weights(&[a.clone(), b.clone()]).unwrap();
        a["assigned_weight"] = json!(0.6);
        assert!(class_weights(&[a, b]).is_err());
    }
}

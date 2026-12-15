//! Passive, local indoor scenario reports. Validation is bound to its actual
//! producer; aggregate exports never contain building or household geometry.
use crate::{
    connectivity_report::{cell, clean_text, csv_cell, source_licence_report},
    contracts,
    indoor_validate::{
        self, AREA, STATE, area_key, artifact, direct_producer, fields, finite, save, text,
    },
    runtime::{Context, executable_sha256, sha256_file, sql_literal},
};
use anyhow::{Context as _, Result, ensure};
use serde::Deserialize;
use serde_json::{Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fmt::Write as _,
    fs,
};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Parameters {
    validation_run_id: String,
    analysis_run_ids: Vec<String>,
    baseline_scenario_manifest_sha256: String,
    report_title: String,
    use_scope: String,
    output_licence_url: Option<String>,
    export_geometry: bool,
}

const LIMITATIONS: &[&str] = &[
    "Entry-loss scenarios are not measured indoor reception, upload speed, RTT, a probability of service adequacy or clinical readiness.",
    "Calibrated scores remain null. No matched joint indoor upload/RTT samples or independent spatial/temporal holdouts are admitted.",
    "Building materials, residential use, occupants, floor weighting, indoor position, orientation, devices and congestion are unknown; the material and population allocation choices are explicit assumptions.",
    "Declared model nonexceedance bounds are not a confidence interval for the selected locality; stipulated bounds and ordinal evidence have their own stated meaning.",
    "Footprint source-selection completeness does not establish detection completeness or household occupancy. Missing footprints do not mean no residents.",
    "Terrain is source context only; native capture time, vertical datum, units and nodata status retain their actual unknowns. Historical SRTM mission dates do not establish per-pixel capture dates.",
    "Every count uses its declared population concept, geographical support and reference period. Mixed source vintages are retained; no missing or suppressed count becomes zero.",
    "Native contextual covariates remain at their source geography. SA2 values are separate panels, never relabelled as SA1 observations or individual health attributes.",
    "Represented rurality classes are contextual support only; absent rural, remote, device, network and time strata have no empirical transportability evidence.",
    "Affordability, prepaid limits, fixed broadband, digital literacy, device access and clinical service availability remain possible constraints on telehealth use.",
    "Material, frequency and allocation alternatives reuse the same people. Their denominators must never be added together or ranked as independent measurements.",
    "This is a local review output. Attribution and inherited source conditions apply to numeric outputs as well as geometry; no redistribution licence or operational endorsement is granted.",
];

fn html_text(value: &str) -> String {
    let mut out = String::with_capacity(value.len());
    for c in value.chars() {
        match c {
            '&' => out.push_str("&amp;"),
            '<' => out.push_str("&lt;"),
            '>' => out.push_str("&gt;"),
            '"' => out.push_str("&quot;"),
            '\'' => out.push_str("&#39;"),
            _ => out.push(c),
        }
    }
    out
}
fn display(v: &Value) -> String {
    if v.is_null() {
        "unavailable".into()
    } else {
        v.as_str()
            .map(str::to_owned)
            .unwrap_or_else(|| v.to_string())
    }
}
fn status_value(row: &Value, field: &str) -> String {
    format!(
        "{} ({})",
        display(&row[field]),
        display(&row[format!("{field}_status")])
    )
}

fn scenario_basis(definition: &Value) -> String {
    let parameters = &definition["model_parameters"];
    match definition["model_kind"].as_str() {
        Some("itu_p2109_entry_loss") => format!(
            "{}; {}; {} GHz; facade elevation angle {} degrees; nonexceedance probabilities lower={}, upper={}",
            display(&parameters["reference"]["recommendation"]),
            display(&parameters["material_class"]),
            display(&parameters["frequency_ghz"]),
            display(&parameters["facade_elevation_angle_degrees"]),
            display(&parameters["nonexceedance_probabilities"]["lower"]),
            display(&parameters["nonexceedance_probabilities"]["upper"])
        ),
        Some("stipulated_entry_loss") => format!(
            "Stipulated loss lower={} dB, upper={} dB; authored scenario values without a percentile interpretation",
            display(&parameters["loss_lower_db"]),
            display(&parameters["loss_upper_db"])
        ),
        Some("ordinal_susceptibility") => {
            "Quantitative loss unavailable; ordinal evidence is not converted to dB".into()
        }
        _ => "Quantitative loss not estimable from admitted evidence".into(),
    }
}
fn rows(summary: &Value) -> Result<&Vec<Value>> {
    summary["area_results"]
        .as_array()
        .context("indoor report result rows absent")
}
fn support<'a>(selection: &'a Value, row: &Value) -> Result<&'a Value> {
    let candidates: Vec<_> = selection["area_support"]
        .as_array()
        .context("indoor report support absent")?
        .iter()
        .filter(|s| {
            area_key(&s["area"]) == area_key(row)
                && s["scenario_manifest_sha256"] == row["scenario_manifest_sha256"]
        })
        .collect();
    ensure!(
        candidates.len() == 1,
        "indoor report support absent or ambiguous"
    );
    Ok(candidates[0])
}

fn report_rows(selection: &Value) -> Result<Vec<Value>> {
    selection["canonical_rows"]
        .as_array()
        .context("indoor canonical report rows absent")?
        .iter()
        .map(|row| {
            let mut output = row.clone();
            let extra = support(selection, row)?;
            for key in [
                "evaluated_fraction",
                "evaluated_fraction_status",
                "partial_known_population_persons",
                "missing_population_cell_count",
                "zero_population_cell_count",
                "source_domain_incomplete_cell_count",
                "no_footprint_cell_count",
                "source_domain_complete",
            ] {
                output[key] = extra[key].clone();
            }
            Ok(output)
        })
        .collect()
}

fn comparison_rows(selection: &Value, baseline: &str) -> Result<Vec<Value>> {
    let definitions = selection["scenarios"]
        .as_array()
        .context("indoor comparison definitions absent")?;
    let base = definitions
        .iter()
        .find(|s| s["scenario_manifest_sha256"] == baseline)
        .context("baseline indoor scenario is not selected")?;
    let mut output = Vec::new();
    for scenario in definitions {
        let hash = text(scenario, "scenario_manifest_sha256")?;
        let before = &base["definition"];
        let after = &scenario["definition"];
        let mut changes = Vec::new();
        for key in [
            "network_scope_id",
            "model_version",
            "period_start",
            "period_end",
            "weight_method",
            "model_kind",
            "outdoor_evidence_kind",
            "exposure_definition",
        ] {
            if before[key] != after[key] {
                changes
                    .push(json!({"dimension":key,"baseline":before[key],"alternative":after[key]}));
            }
        }
        for key in [
            "frequency_ghz",
            "material_class",
            "facade_elevation_angle_degrees",
            "nonexceedance_probabilities",
            "exposure_predicate",
            "loss_lower_db",
            "loss_upper_db",
            "outdoor_power_dbm",
        ] {
            if before["model_parameters"][key] != after["model_parameters"][key] {
                changes.push(json!({"dimension":key,"baseline":before["model_parameters"][key],"alternative":after["model_parameters"][key]}));
            }
        }
        let selected = selection["canonical_rows"].as_array().unwrap();
        let mut areas = Vec::new();
        for row in selected
            .iter()
            .filter(|r| r["scenario_manifest_sha256"] == hash)
        {
            let prior = selected.iter().find(|r| {
                r["scenario_manifest_sha256"] == baseline && area_key(r) == area_key(row)
            });
            let comparable = prior.is_some_and(|r| {
                [
                    "population_concept",
                    "reference_period",
                    "population_basis",
                    "period_start",
                    "period_end",
                    "network_scope_id",
                    "eligible_population_persons",
                    "eligible_population_persons_status",
                ]
                .iter()
                .all(|f| r[*f] == row[*f])
            });
            let delta = |field: &str| {
                if comparable {
                    row[field]
                        .as_f64()
                        .zip(prior.unwrap()[field].as_f64())
                        .map(|(a, b)| a - b)
                } else {
                    None
                }
            };
            areas.push(json!({"area":fields(row,AREA),"same_denominator_and_support_definition":comparable,"evaluated_population_change_persons":delta("evaluated_population_persons"),"attenuation_lower_change_db":delta("attenuation_lower_db"),"attenuation_upper_change_db":delta("attenuation_upper_db"),"interpretation":"Stipulated scenario sensitivity, not an observed improvement or service probability"}));
        }
        output.push(json!({"baseline_scenario_manifest_sha256":baseline,"alternative_scenario_manifest_sha256":hash,"changed_dimensions":changes,"areas":areas,"frequency_monotonicity_asserted":false,"area_ranking_produced":false}));
    }
    Ok(output)
}

fn scenario_totals(result_rows: &[Value]) -> Result<Vec<Value>> {
    let mut groups: BTreeMap<String, Vec<&Value>> = BTreeMap::new();
    for row in result_rows {
        let key = fields(
            row,
            &[
                "scenario_manifest_sha256",
                "area_type",
                "geography_version",
                "population_concept",
                "reference_period",
                "population_basis",
                "weight_method",
            ],
        );
        groups.entry(key.to_string()).or_default().push(row);
    }
    let mut results = Vec::new();
    for (key, group) in groups {
        let mut summary: Value = serde_json::from_str(&key)?;
        summary["area_count"] = json!(group.len());
        for field in [
            "eligible_population_persons",
            "evaluated_population_persons",
            "unevaluated_population_persons",
        ] {
            let mut total = Some(0.0);
            let mut statuses = BTreeSet::new();
            for row in &group {
                total = total.zip(row[field].as_f64()).map(|(a, b)| a + b);
                statuses.insert(text(row, &format!("{field}_status"))?.to_owned());
            }
            summary[field] = json!(total);
            summary[format!("{field}_source_statuses")] = json!(statuses);
        }
        summary["partial_known_population_persons"] = json!(
            group
                .iter()
                .map(|r| r["partial_known_population_persons"].as_f64().unwrap())
                .sum::<f64>()
        );
        summary["missing_population_cell_count"] = json!(
            group
                .iter()
                .map(|r| r["missing_population_cell_count"].as_u64().unwrap())
                .sum::<u64>()
        );
        summary["calibrated_score"] = Value::Null;
        summary["aggregation_scope"] =
            json!("disjoint selected native areas within this exact scenario only");
        results.push(summary);
    }
    Ok(results)
}

fn markdown(summary: &Value) -> Result<String> {
    let mut out = format!("# {}\n\n", clean_text(text(summary, "report_title")?));
    out.push_str("**Local indoor entry-loss scenario report. Calibrated service adequacy is unavailable.**\n\nThe question is how explicit material, frequency and population-allocation assumptions change plausible indoor attenuation and the population support for that calculation. Neither footprints nor outdoor coverage establish that a resident can complete a telehealth consultation.\n\n");
    writeln!(
        out,
        "Frozen protocol {} (SHA256 {}). The scenario validation checks producer identity, native geometry and population arithmetic; empirical indoor performance remains unvalidated.\n",
        cell(&summary["protocol"]["protocol_id"]),
        cell(&summary["protocol"]["sha256"])
    )?;
    out.push_str("## Declared scenario assumptions\n\nModel probabilities describe nonexceedance of entry loss. Stipulated bounds and ordinal evidence retain their own stated meaning. The population allocation method and network scope remain explicit.\n\n| Scenario | Model basis | Population allocation | Network scope |\n| --- | --- | --- | --- |\n");
    for scenario in summary["scenarios"].as_array().unwrap() {
        let definition = &scenario["definition"];
        writeln!(
            out,
            "| {} | {} | {} | {} |",
            cell(&definition["scenario_id"]),
            clean_text(&scenario_basis(definition)),
            cell(&definition["weight_method"]),
            cell(&definition["network_scope_id"])
        )?;
    }
    out.push_str("\n## Selected area results\n\nCounts are persons; entry loss is dB. Every value is accompanied by its status. Population concept and reference period remain in the downloadable CSV and exact JSON. Alternatives share the same population and must not be added.\n\n| Scenario | Area and vintage | Population concept / reference | Entry-loss bounds (dB) | Eligible | Evaluated | Unevaluated | Evaluated fraction | Missing cells | Calibrated score |\n| --- | --- | --- | --- | --- | --- | --- | --- | ---: | --- |\n");
    for row in rows(summary)? {
        writeln!(
            out,
            "| {} | {} / {} / {} | {} / {} / {} | {} – {} | {} | {} | {} | {} | {} | {} |",
            cell(&row["scenario_id"]),
            cell(&row["area_type"]),
            cell(&row["area_code"]),
            cell(&row["geography_version"]),
            cell(&row["population_concept"]),
            cell(&row["reference_period"]),
            cell(&row["population_basis"]),
            clean_text(&status_value(row, "attenuation_lower_db")),
            clean_text(&status_value(row, "attenuation_upper_db")),
            clean_text(&status_value(row, "eligible_population_persons")),
            clean_text(&status_value(row, "evaluated_population_persons")),
            clean_text(&status_value(row, "unevaluated_population_persons")),
            clean_text(&status_value(row, "evaluated_fraction")),
            cell(&row["missing_population_cell_count"]),
            clean_text(&status_value(row, "calibrated_score"))
        )?;
    }
    out.push_str("\nDeclared nonexceedance probabilities describe the stipulated model distribution, not a confidence interval for local residents. Unknown population, suppressed source cells, observed zero and unevaluated support remain different states. Conditional footprint allocation assumes the declared population resides on the selected footprint support; it does not observe occupants.\n\n## Illustrative joint upload/RTT endpoints\n\nThese thresholds are research alternatives, not universal clinical standards. No joint indoor measurements were admitted. Zero admitted measurements does not mean zero residents with adequate service.\n\n| Upload minimum (Mbps) | RTT maximum (ms) | Assessment | Admitted joint samples | Calibrated score |\n| ---: | ---: | --- | ---: | --- |\n");
    for panel in summary["illustrative_endpoint_sensitivities"]
        .as_array()
        .unwrap()
    {
        writeln!(
            out,
            "| {} | {} | {} | {} | unavailable |",
            cell(&panel["minimum_upload_mbps"]),
            cell(&panel["maximum_rtt_ms"]),
            cell(&panel["assessment_status"]),
            cell(&panel["admitted_joint_sample_count"])
        )?;
    }
    out.push_str("\n## Context and represented support\n\nAll native rurality class rows and their assignment weights are retained below. Absent classes are not silently assigned an urban label. Contextual support does not establish rural or remote predictive accuracy. Health and disadvantage covariates remain separate panels at their original native geography; no SA2 value is relabelled as SA1.\n\n");
    for context in summary["context"].as_array().unwrap() {
        out.push_str("| Native area | Classification and version | Class | Assignment weight | Status |\n| --- | --- | --- | --- | --- |\n");
        for row in context["native_context"]["classifications"]
            .as_array()
            .unwrap()
        {
            writeln!(
                out,
                "| {} / {} / {} | {} / {} | {} | {} | {} |",
                cell(&row["area_type"]),
                cell(&row["area_code"]),
                cell(&row["geography_version"]),
                cell(&row["classification_id"]),
                cell(&row["classification_version"]),
                cell(&row["class_code"]),
                cell(&row["assigned_weight"]),
                cell(&row["value_status"])
            )?;
        }
        out.push_str("\nNative contextual values, denominators and statuses are preserved in summary.json; they do not change population weighting.\n\n");
        out.push_str("| Terrain source | Valid / total cells | Masked cells | Nodata cells | Valid zero / negative cells | Incomplete native support | Capture / vertical datum / unit status |\n| --- | --- | --- | --- | --- | --- | --- |\n");
        for terrain in context["terrain"].as_array().unwrap() {
            let grid = &terrain["native_grid_support"];
            let counts = &grid["summary"];
            writeln!(
                out,
                "| {} | {} / {} | {} | {} | {} / {} | {} | {} / {} / {} |",
                cell(&terrain["source_release_id"]),
                cell(&counts["valid_cells"]),
                cell(&counts["pixel_count"]),
                cell(&counts["masked_cells"]),
                cell(&counts["nodata_cells"]),
                cell(&counts["zero_valid_cells"]),
                cell(&counts["negative_valid_cells"]),
                cell(&grid["incomplete_support"]),
                cell(&terrain["native_capture_status"]),
                cell(&terrain["vertical_crs_status"]),
                cell(&terrain["height_unit_status"])
            )?;
        }
        out.push_str("\nMasked and nodata counts can overlap; they are not added. Terrain remains context only. Missing terrain does not become zero elevation or an RF estimate.\n\n");
    }
    out.push_str("## Interpretation and limits\n\n");
    for limit in LIMITATIONS {
        writeln!(out, "- {}", clean_text(limit))?;
    }
    out.push_str("\n## Source conditions and attribution\n\nNumeric exports retain inherited source conditions. Source, terms and model hashes, original dates and exact producing identities are in summary.json and source-licences.json. No source data or ITU document is republished here.\n\n");
    for s in summary["source_licence_report"]["sources"]
        .as_array()
        .unwrap()
    {
        writeln!(
            out,
            "- {}: {}. Licence: {}; redistribution: {}. {}",
            cell(&s["source_release_id"]),
            cell(&s["attribution"]),
            cell(&s["licence_name"]),
            cell(&s["redistribution_status"]),
            cell(&s["limitations"])
        )?;
    }
    Ok(out)
}

fn html(summary: &Value) -> Result<String> {
    let title = html_text(text(summary, "report_title")?);
    let mut out = format!(
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width, initial-scale=1\"><title>{title}</title><style>body{{font:16px system-ui,sans-serif;max-width:1200px;margin:2rem auto;padding:0 1rem;color:#172b3a}}table{{border-collapse:collapse;width:100%;font-size:.9rem}}th,td{{padding:.5rem;border:1px solid #c7d3df;text-align:left;vertical-align:top}}th{{background:#e9f0f6}}.table{{overflow:auto}}.notice{{border-left:5px solid #b56c18;background:#fff5df;padding:1rem}}h2{{margin-top:2rem}}</style></head><body><h1>{title}</h1><p class=\"notice\"><strong>Scenario integrity verified; empirical indoor service adequacy remains unavailable.</strong> No calibrated score, joint indoor upload/RTT observation or clinical-readiness claim is produced.</p><p>Population support and material/frequency alternatives are explicit assumptions. Declared model quantiles are nonexceedance probabilities, not a confidence interval for local service performance.</p><h2>Area results</h2><div class=\"table\"><table><thead><tr><th>Scenario</th><th>Area / vintage</th><th>Population reference</th><th>Loss bounds (dB)</th><th>Eligible persons</th><th>Evaluated persons</th><th>Unevaluated persons</th><th>Evaluated fraction</th><th>Calibrated score</th></tr></thead><tbody>"
    );
    for row in rows(summary)? {
        let values = [
            display(&row["scenario_id"]),
            format!(
                "{} {} / {}",
                display(&row["area_type"]),
                display(&row["area_code"]),
                display(&row["geography_version"])
            ),
            format!(
                "{} / {} / {}",
                display(&row["population_concept"]),
                display(&row["reference_period"]),
                display(&row["population_basis"])
            ),
            format!(
                "{} – {}",
                status_value(row, "attenuation_lower_db"),
                status_value(row, "attenuation_upper_db")
            ),
            status_value(row, "eligible_population_persons"),
            status_value(row, "evaluated_population_persons"),
            status_value(row, "unevaluated_population_persons"),
            status_value(row, "evaluated_fraction"),
            status_value(row, "calibrated_score"),
        ];
        out.push_str("<tr>");
        for value in values {
            write!(out, "<td>{}</td>", html_text(&value))?;
        }
        out.push_str("</tr>");
    }
    out.push_str("</tbody></table></div><h2>Declared scenario assumptions</h2><div class=\"table\"><table><thead><tr><th>Scenario</th><th>Model basis</th><th>Population allocation</th><th>Network scope</th></tr></thead><tbody>");
    for scenario in summary["scenarios"].as_array().unwrap() {
        let definition = &scenario["definition"];
        write!(
            out,
            "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>",
            html_text(&display(&definition["scenario_id"])),
            html_text(&scenario_basis(definition)),
            html_text(&display(&definition["weight_method"])),
            html_text(&display(&definition["network_scope_id"]))
        )?;
    }
    out.push_str("</tbody></table></div><h2>Illustrative upload/RTT scenarios</h2><p>The thresholds are research alternatives. All remain not estimable, with zero admitted joint samples and null calibrated scores.</p><ul>");
    for p in summary["illustrative_endpoint_sensitivities"]
        .as_array()
        .unwrap()
    {
        write!(
            out,
            "<li>Upload ≥ {} Mbps and RTT ≤ {} ms: {}</li>",
            html_text(&display(&p["minimum_upload_mbps"])),
            html_text(&display(&p["maximum_rtt_ms"])),
            html_text(&display(&p["assessment_status"]))
        )?;
    }
    out.push_str("</ul><h2>Source context and limitations</h2><ul>");
    for limit in LIMITATIONS {
        write!(out, "<li>{}</li>", html_text(limit))?;
    }
    out.push_str("</ul><h2>Native terrain context</h2><p>Masked and nodata counts can overlap; they are not added. Terrain remains context only. Missing terrain does not become zero elevation or an RF estimate.</p><div class=\"table\"><table><thead><tr><th>Source</th><th>Valid / total cells</th><th>Masked</th><th>Nodata</th><th>Valid zero / negative</th><th>Incomplete support</th><th>Capture / vertical datum / unit status</th></tr></thead><tbody>");
    for context in summary["context"].as_array().unwrap() {
        for terrain in context["terrain"].as_array().unwrap() {
            let grid = &terrain["native_grid_support"];
            let counts = &grid["summary"];
            write!(
                out,
                "<tr><td>{}</td><td>{} / {}</td><td>{}</td><td>{}</td><td>{} / {}</td><td>{}</td><td>{} / {} / {}</td></tr>",
                html_text(&display(&terrain["source_release_id"])),
                html_text(&display(&counts["valid_cells"])),
                html_text(&display(&counts["pixel_count"])),
                html_text(&display(&counts["masked_cells"])),
                html_text(&display(&counts["nodata_cells"])),
                html_text(&display(&counts["zero_valid_cells"])),
                html_text(&display(&counts["negative_valid_cells"])),
                html_text(&display(&grid["incomplete_support"])),
                html_text(&display(&terrain["native_capture_status"])),
                html_text(&display(&terrain["vertical_crs_status"])),
                html_text(&display(&terrain["height_unit_status"]))
            )?;
        }
    }
    out.push_str("</tbody></table></div><p>Exact native classification weights, covariate numerators/denominators, original source dates and producer hashes are retained in the accompanying JSON. The separate local map shows evaluated population support, not reception or service availability.</p><h2>Source attribution</h2><ul>");
    for s in summary["source_licence_report"]["sources"]
        .as_array()
        .unwrap()
    {
        write!(
            out,
            "<li>{}: {}. {}. Redistribution: {}.</li>",
            html_text(&display(&s["source_release_id"])),
            html_text(&display(&s["attribution"])),
            html_text(&display(&s["licence_name"])),
            html_text(&display(&s["redistribution_status"]))
        )?;
    }
    out.push_str("</ul></body></html>\n");
    Ok(out)
}

fn csv(summary: &Value) -> Result<Vec<u8>> {
    let mut columns = vec![
        "area_type".to_owned(),
        "area_code".to_owned(),
        "geography_version".to_owned(),
        "scenario_id".to_owned(),
    ];
    for field in contracts::schema()["$defs"]["indoor_viability"]["properties"]
        .as_object()
        .context("indoor row schema absent")?
        .keys()
    {
        if !columns.contains(field) {
            columns.push(field.clone());
        }
    }
    columns.extend(
        [
            "evaluated_fraction",
            "evaluated_fraction_status",
            "partial_known_population_persons",
            "missing_population_cell_count",
            "zero_population_cell_count",
            "source_domain_incomplete_cell_count",
            "no_footprint_cell_count",
            "source_domain_complete",
        ]
        .map(str::to_owned),
    );
    let mut writer = csv::WriterBuilder::new()
        .quote_style(csv::QuoteStyle::Always)
        .from_writer(Vec::new());
    writer.write_record(&columns)?;
    for row in rows(summary)? {
        writer.write_record(columns.iter().map(|field| csv_cell(&row[field])))?;
    }
    Ok(writer.into_inner()?)
}

fn map_path(geometry: &Value) -> Result<String> {
    fn ring(out: &mut String, coordinates: &Value) -> Result<()> {
        let points = coordinates.as_array().context("local map ring absent")?;
        ensure!(!points.is_empty(), "local map ring empty");
        for (i, p) in points.iter().enumerate() {
            let xy = p.as_array().context("local map XY missing")?;
            ensure!(xy.len() == 2, "local map coordinates must be XY");
            write!(
                out,
                "{}{},{} ",
                if i == 0 { "M" } else { "L" },
                finite(&xy[0])?,
                -finite(&xy[1])?
            )?;
        }
        out.push_str("Z ");
        Ok(())
    }
    let mut out = String::new();
    match text(geometry, "type")? {
        "Polygon" => {
            for r in geometry["coordinates"]
                .as_array()
                .context("local map polygon absent")?
            {
                ring(&mut out, r)?;
            }
        }
        "MultiPolygon" => {
            for p in geometry["coordinates"]
                .as_array()
                .context("local map multipolygon absent")?
            {
                for r in p.as_array().context("local map polygon absent")? {
                    ring(&mut out, r)?;
                }
            }
        }
        _ => anyhow::bail!("local indoor map supports only native area polygons"),
    }
    Ok(out)
}

fn local_map(ctx: &Context, summary: &Value) -> Result<Value> {
    let directory = ctx.output.join("local-map");
    fs::create_dir(&directory)?;
    let mut areas = BTreeMap::new();
    let mut map_rows = Vec::new();
    for row in rows(summary)? {
        let matches: Vec<_> = contracts::rows(&ctx.bundle, "area")
            .iter()
            .filter(|a| area_key(a) == area_key(row))
            .collect();
        ensure!(
            matches.len() == 1,
            "indoor map requires exact native target area geometry"
        );
        let area = matches[0];
        areas.insert(
            area_key(row),
            json!({"area_key":area_key(row),"geometry":area["geometry"]}),
        );
        let mut item = fields(
            row,
            &[
                "area_type",
                "area_code",
                "geography_version",
                "scenario_id",
                "scenario_manifest_sha256",
                "assessment_status",
                "eligible_population_persons",
                "eligible_population_persons_status",
                "evaluated_population_persons",
                "evaluated_population_persons_status",
                "unevaluated_population_persons",
                "unevaluated_population_persons_status",
                "evaluated_fraction",
                "evaluated_fraction_status",
            ],
        );
        item["geometry"] = area["geometry"].clone();
        map_rows.push(item);
    }
    let areas_path = directory.join("area-input.json");
    save(&areas_path, &json!(areas.into_values().collect::<Vec<_>>()))?;
    let area_sql = format!(
        "SELECT area_key,ST_Transform(ST_GeomFromHEXWKB(geometry),'EPSG:7844','EPSG:9473',always_xy:=true) g FROM read_json({},columns={{area_key:'VARCHAR',geometry:'VARCHAR'}})",
        sql_literal(&areas_path.to_string_lossy())
    );
    let overlap=ctx.query(&format!("WITH areas AS ({area_sql}) SELECT coalesce(max(ST_Area(ST_Intersection(a.g,b.g))),0) overlap FROM areas a JOIN areas b ON a.area_key<b.area_key AND ST_Intersects(a.g,b.g);"))?;
    ensure!(
        finite(&overlap[0]["overlap"])? <= 1e-6,
        "indoor report target areas overlap; disjoint aggregate is unavailable"
    );
    let shapes=ctx.query(&format!("WITH areas AS ({area_sql}) SELECT area_key,ST_AsGeoJSON(g) geojson,ST_XMin(g) xmin,ST_XMax(g) xmax,ST_YMin(g) ymin,ST_YMax(g) ymax FROM areas ORDER BY area_key;"))?;
    ensure!(!shapes.is_empty(), "indoor map target set empty");
    let xmin = shapes
        .iter()
        .map(|s| finite(&s["xmin"]))
        .collect::<Result<Vec<_>>>()?
        .into_iter()
        .fold(f64::INFINITY, f64::min);
    let xmax = shapes
        .iter()
        .map(|s| finite(&s["xmax"]))
        .collect::<Result<Vec<_>>>()?
        .into_iter()
        .fold(f64::NEG_INFINITY, f64::max);
    let ymin = shapes
        .iter()
        .map(|s| finite(&s["ymin"]))
        .collect::<Result<Vec<_>>>()?
        .into_iter()
        .fold(f64::INFINITY, f64::min);
    let ymax = shapes
        .iter()
        .map(|s| finite(&s["ymax"]))
        .collect::<Result<Vec<_>>>()?
        .into_iter()
        .fold(f64::NEG_INFINITY, f64::max);
    let width = xmax - xmin;
    let height = ymax - ymin;
    ensure!(
        width > 0.0 && height > 0.0,
        "indoor map has empty spatial extent"
    );
    let mut output = String::from(
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width, initial-scale=1\"><title>Indoor scenario population support</title><style>body{font:16px system-ui,sans-serif;max-width:1000px;margin:2rem auto;padding:0 1rem;color:#172b3a}svg{max-height:550px;width:100%;background:#f6f8fa}table{border-collapse:collapse;width:100%}td,th{padding:.5rem;border:1px solid #bbc8d5}section{margin-top:2rem}</style></head><body><h1>Indoor scenario population support</h1><p>Exact native target areas; EPSG:9473 equal-area display. This map shows evaluated population support, not indoor reception, coverage or a service probability. The separate area-support.parquet preserves canonical EPSG:7844 geometry and every exported support status.</p><p>Blue intensity: evaluated fraction. Orange: known population wholly unevaluated. Grey hatch: unknown or suppressed support. White: observed zero population. Purple: quantitative attenuation not estimable. Neither missing nor zero support means no reception.</p><nav><ul>",
    );
    let definitions = summary["scenarios"].as_array().unwrap();
    for (i, s) in definitions.iter().enumerate() {
        write!(
            output,
            "<li><a href=\"#scenario-{i}\">{}</a></li>",
            html_text(&display(&s["definition"]["scenario_id"]))
        )?;
    }
    output.push_str("</ul></nav>");
    for (i, s) in definitions.iter().enumerate() {
        let hash = &s["scenario_manifest_sha256"];
        write!(
            output,
            "<section id=\"scenario-{i}\"><h2>{}</h2><svg role=\"img\" aria-label=\"Evaluated population support by native area\" viewBox=\"{} {} {} {}\"><defs><pattern id=\"unknown-{i}\" width=\"{}\" height=\"{}\" patternUnits=\"userSpaceOnUse\"><rect width=\"100%\" height=\"100%\" fill=\"#d4d8df\"/><path d=\"M0,0 L{},{}\" stroke=\"#727b87\" stroke-width=\"{}\"/></pattern></defs>",
            html_text(&display(&s["definition"]["scenario_id"])),
            xmin,
            -ymax,
            width,
            height,
            width / 30.0,
            width / 30.0,
            width / 30.0,
            width / 30.0,
            width / 300.0
        )?;
        for shape in &shapes {
            let selected = rows(summary)?
                .iter()
                .find(|r| {
                    r["scenario_manifest_sha256"] == *hash
                        && area_key(r) == shape["area_key"].as_str().unwrap()
                })
                .context("indoor map scenario area missing")?;
            let color = if selected["eligible_population_persons"].as_f64() == Some(0.0) {
                "#ffffff".into()
            } else if selected["eligible_population_persons"].is_null() {
                format!("url(#unknown-{i})")
            } else if selected["assessment_status"] == "not_estimable" {
                "#b497ce".into()
            } else if let Some(f) = selected["evaluated_fraction"].as_f64() {
                if f == 0.0 {
                    "#e5a44e".into()
                } else {
                    let shade = (235.0 - 170.0 * f.clamp(0.0, 1.0)).round() as u8;
                    format!(
                        "rgb({shade},{},{})",
                        (f64::from(shade) + 15.0).min(255.0) as u8,
                        (f64::from(shade) + 35.0).min(255.0) as u8
                    )
                }
            } else {
                format!("url(#unknown-{i})")
            };
            let geo: Value = match shape["geojson"].as_str() {
                Some(raw) => serde_json::from_str(raw)?,
                None => shape["geojson"].clone(),
            };
            let title = format!(
                "{} {} / {}: {}; evaluated fraction {}; eligible {}",
                display(&selected["area_type"]),
                display(&selected["area_code"]),
                display(&selected["geography_version"]),
                display(&selected["assessment_status"]),
                status_value(selected, "evaluated_fraction"),
                status_value(selected, "eligible_population_persons")
            );
            write!(
                output,
                "<path d=\"{}\" fill=\"{}\" fill-rule=\"evenodd\" stroke=\"#263b50\" stroke-width=\"{}\"><title>{}</title></path>",
                map_path(&geo)?,
                color,
                width / 1000.0,
                html_text(&title)
            )?;
        }
        output.push_str("</svg><table><thead><tr><th>Native area</th><th>Assessment</th><th>Eligible persons</th><th>Evaluated persons</th><th>Unevaluated persons</th><th>Evaluated fraction</th></tr></thead><tbody>");
        for row in rows(summary)?
            .iter()
            .filter(|r| r["scenario_manifest_sha256"] == *hash)
        {
            write!(
                output,
                "<tr><td>{} {} / {}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>",
                html_text(&display(&row["area_type"])),
                html_text(&display(&row["area_code"])),
                html_text(&display(&row["geography_version"])),
                html_text(&display(&row["assessment_status"])),
                html_text(&status_value(row, "eligible_population_persons")),
                html_text(&status_value(row, "evaluated_population_persons")),
                html_text(&status_value(row, "unevaluated_population_persons")),
                html_text(&status_value(row, "evaluated_fraction"))
            )?;
        }
        output.push_str("</tbody></table></section>");
    }
    output.push_str("<p>Local analytical use only. Source conditions, unknown material/occupancy and mixed vintages remain in the companion report. This map grants no redistribution permission.</p></body></html>\n");
    fs::write(directory.join("map.html"), output)?;
    let map_input = directory.join("map-input.json");
    save(&map_input, &json!(map_rows))?;
    let parquet = directory.join("area-support.parquet");
    let mut geo = ctx.bundle["tables"]["area"]["geo"].clone();
    ensure!(
        geo.is_object(),
        "indoor map canonical area CRS metadata absent"
    );
    let kinds=ctx.query(&format!("SELECT DISTINCT ST_GeometryType(ST_GeomFromHEXWKB(geometry))::VARCHAR kind FROM read_json({},columns={{area_key:'VARCHAR',geometry:'VARCHAR'}}) ORDER BY kind;",sql_literal(&areas_path.to_string_lossy())))?;
    geo["columns"]["geometry"]["geometry_types"] = json!(
        kinds
            .iter()
            .map(|r| match r["kind"].as_str().unwrap() {
                "POLYGON" => "Polygon",
                "MULTIPOLYGON" => "MultiPolygon",
                _ => "invalid",
            })
            .collect::<Vec<_>>()
    );
    ctx.execute(&format!("COPY (SELECT area_type,area_code,geography_version,scenario_id,scenario_manifest_sha256,assessment_status,eligible_population_persons,eligible_population_persons_status,evaluated_population_persons,evaluated_population_persons_status,unevaluated_population_persons,unevaluated_population_persons_status,evaluated_fraction,evaluated_fraction_status,from_hex(geometry) geometry FROM read_json({},columns={{area_type:'VARCHAR',area_code:'VARCHAR',geography_version:'VARCHAR',scenario_id:'VARCHAR',scenario_manifest_sha256:'VARCHAR',assessment_status:'VARCHAR',eligible_population_persons:'DOUBLE',eligible_population_persons_status:'VARCHAR',evaluated_population_persons:'DOUBLE',evaluated_population_persons_status:'VARCHAR',unevaluated_population_persons:'DOUBLE',unevaluated_population_persons_status:'VARCHAR',evaluated_fraction:'DOUBLE',evaluated_fraction_status:'VARCHAR',geometry:'VARCHAR'}}) ORDER BY scenario_manifest_sha256,area_type,area_code,geography_version) TO {} (FORMAT PARQUET,COMPRESSION ZSTD,KV_METADATA {{geo:{}}});",sql_literal(&map_input.to_string_lossy()),sql_literal(&parquet.to_string_lossy()),sql_literal(&geo.to_string())))?;
    let count = ctx.query(&format!(
        "SELECT count(*) n FROM read_parquet({});",
        sql_literal(&parquet.to_string_lossy())
    ))?;
    ensure!(
        count[0]["n"] == rows(summary)?.len() as u64,
        "indoor local map join changed result grain"
    );
    let physical = ctx.query(&format!(
        "SELECT count(*) n FROM parquet_schema({}) WHERE name='geometry' AND type='BYTE_ARRAY';",
        sql_literal(&parquet.to_string_lossy())
    ))?;
    ensure!(
        physical[0]["n"] == 1,
        "indoor local map geometry is not physical binary WKB"
    );
    let native = ctx.query(&format!(
        "WITH original AS (SELECT area_type,area_code,geography_version,scenario_manifest_sha256,ST_GeomFromHEXWKB(geometry) g FROM read_json({},columns={{area_type:'VARCHAR',area_code:'VARCHAR',geography_version:'VARCHAR',scenario_manifest_sha256:'VARCHAR',geometry:'VARCHAR'}})) SELECT count(*) n, count(*) FILTER(WHERE NOT ST_IsValid(p.geometry) OR ST_IsEmpty(p.geometry) OR ST_HasZ(p.geometry) OR ST_HasM(p.geometry) OR NOT ST_Equals(p.geometry,o.g)) bad FROM read_parquet({}) p JOIN original o USING(area_type,area_code,geography_version,scenario_manifest_sha256);",
        sql_literal(&map_input.to_string_lossy()), sql_literal(&parquet.to_string_lossy())
    ))?;
    ensure!(
        native[0]["n"] == rows(summary)?.len() as u64 && native[0]["bad"] == 0,
        "indoor local map geometry differs from original canonical area support"
    );
    let metadata = ctx.query(&format!(
        "SELECT decode(value) value FROM parquet_kv_metadata({}) WHERE decode(key)='geo';",
        sql_literal(&parquet.to_string_lossy())
    ))?;
    ensure!(
        metadata.len() == 1 && serde_json::from_str::<Value>(text(&metadata[0], "value")?)? == geo,
        "indoor local map CRS metadata differs"
    );
    fs::remove_file(areas_path)?;
    fs::remove_file(map_input)?;
    let manifest = json!({"schema_version":"track05-local-map-1","geometry_crs":"EPSG:7844","display_crs":"EPSG:9473","canonical_result":"ordinary indoor_viability Parquet unchanged","result_row_count":rows(summary)?.len(),"files":[{"path":"map.html","sha256":sha256_file(&directory.join("map.html"))?},{"path":"area-support.parquet","sha256":sha256_file(&parquet)?}],"geometry_source_hashes":contracts::rows(&ctx.bundle,"area").iter().filter(|a|rows(summary).unwrap().iter().any(|r|area_key(r)==area_key(a))).map(|a|json!({"area":fields(a,AREA),"geometry_sha256":crate::runtime::sha256_bytes(&hex::decode(a["geometry"].as_str().unwrap()).unwrap()),"source_release_id":a["source_release_id"]})).collect::<Vec<_>>(),"source_licence_decision":"local_analytical_only_no_redistribution_permission","scientific_review_state":STATE,"calibrated_score_available":false,"remote_assets":false});
    save(&directory.join("map-manifest.json"), &manifest)?;
    Ok(manifest)
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    let p: Parameters = serde_json::from_value(ctx.job.parameters.clone())?;
    ensure!(
        !p.report_title.trim().is_empty() && p.report_title.len() <= 2000,
        "indoor report title must be bounded and nonempty"
    );
    ensure!(
        p.use_scope == "local_review" && p.output_licence_url.is_none() && !p.export_geometry,
        "indoor report is local_review only; redistribution/geometry export is not qualified"
    );
    let validation = direct_producer(ctx, &p.validation_run_id, "indoor-validate")?;
    let receipt = artifact(
        &validation.directory,
        &validation.run,
        "validation/indoor-validation.json",
    )?;
    ensure!(
        receipt["schema_version"] == "track05-scenario-validation-1"
            && receipt["status"] == "passed"
            && receipt["validation_run_id"] == p.validation_run_id
            && receipt["qualification_kind"] == "scenario_integrity_and_support_only"
            && receipt["empirical_model_validated"] == false
            && receipt["calibration_receipt_created"] == false,
        "indoor report lacks an actual qualified scenario-integrity validation producer"
    );
    let selection = indoor_validate::inspect(ctx, &p.analysis_run_ids, false)?;
    ensure!(
        receipt["selection"] == selection
            && receipt["selected_producers"] == selection["selected_producers"],
        "indoor report selection differs from exact validated producer/support set"
    );
    let declared: BTreeSet<_> = validation.original["parameters"]["analysis_run_ids"]
        .as_array()
        .context("validation selected producer set absent")?
        .iter()
        .map(|v| v.as_str().unwrap().to_owned())
        .collect();
    ensure!(
        declared == p.analysis_run_ids.iter().cloned().collect(),
        "indoor report omits or adds a validated producer"
    );
    let sources: Vec<_> = contracts::rows(&ctx.bundle, "source_release")
        .iter()
        .filter(|s| {
            s["receipt_status"] == "verified_asset" && s["analysis_eligibility"] == "eligible"
        })
        .cloned()
        .collect();
    let licences = source_licence_report(&sources, "local_review", false, None)?;
    let result_rows = report_rows(&selection)?;
    let summary = json!({"schema_version":"track05-local-scenario-report-1","report_title":p.report_title,"protocol":selection["protocol"],"baseline_scenario_manifest_sha256":p.baseline_scenario_manifest_sha256,"area_results":result_rows,"scenario_totals":scenario_totals(&result_rows)?,"scenarios":selection["scenarios"],"scenario_comparisons":comparison_rows(&selection,&p.baseline_scenario_manifest_sha256)?,"selected_producers":selection["selected_producers"],"context":selection["context"],"illustrative_endpoint_sensitivities":selection["illustrative_endpoint_sensitivities"],"validation":{"validation_run_id":p.validation_run_id,"bundle_sha256":validation.bundle_sha256,"manifest_sha256":validation.manifest_sha256,"artifact_sha256":sha256_file(&validation.directory.join("validation/indoor-validation.json"))?,"qualification_kind":"scenario_integrity_and_support_only","empirical_model_validated":false},"source_licence_report":licences,"source_vintages":sources.iter().map(|s|fields(s,&["source_release_id","publisher","published_at","retrieved_at","observed_start","observed_end","reference_period","period_type","date_precision","limitations","sha256","terms_sha256"])).collect::<Vec<_>>(),"future_empirical_requirements":indoor_validate::future_requirements(),"scientific_review_state":STATE,"calibrated_score_available":false,"admitted_joint_indoor_samples":0,"limitations":LIMITATIONS,"geometry_included":false,"publication_performed":false});
    let directory = ctx.output.join("report");
    fs::create_dir(&directory)?;
    save(&directory.join("summary.json"), &summary)?;
    save(&directory.join("source-licences.json"), &licences)?;
    fs::write(directory.join("report.md"), markdown(&summary)?)?;
    fs::write(directory.join("report.html"), html(&summary)?)?;
    fs::write(directory.join("area-results.csv"), csv(&summary)?)?;
    let mut files = Vec::new();
    for name in [
        "report.md",
        "report.html",
        "area-results.csv",
        "summary.json",
        "source-licences.json",
    ] {
        files.push(json!({"path":name,"sha256":sha256_file(&directory.join(name))?}));
    }
    let manifest = json!({"schema_version":"track05-portable-report-1","report_run_id":ctx.run_id,"files":files,"analysis_run_ids":p.analysis_run_ids,"validation_run_id":p.validation_run_id,"protocol":selection["protocol"],"scientific_review_state":STATE,"source_licence_report":licences,"network_mode":"offline","geometry_included":false,"publication_performed":false,"calibrated_score_available":false,"executable_sha256":executable_sha256()?,"code_commit":env!("DHE_BUILD_COMMIT"),"build_source_dirty":env!("DHE_BUILD_SOURCE_DIRTY")=="true","scope":"Only report/ is the portable aggregate directory; local-map/ is separate local analytical geometry. No redistribution permission is granted.","excluded_fields":["building geometry","source building IDs","household occupants","measurement/device identifiers","raster pixels"],"csv_text_policy":"Every field quoted; formula-like source text remains literal. Canonical JSON preserves the exact original values."});
    save(&directory.join("manifest.json"), &manifest)?;
    local_map(ctx, &summary)?;
    Ok(
        json!({"report_directory":"report","portable_manifest":"report/manifest.json","local_map":"local-map/map.html","local_map_geoparquet":"local-map/area-support.parquet","analysis_count":p.analysis_run_ids.len(),"scenario_count":selection["scenarios"].as_array().unwrap().len(),"result_rows":result_rows.len(),"scientific_review_state":STATE,"source_licence_decision":licences["decision"],"canonical_rows_reestimated":false,"empirical_model_validated":false,"calibrated_score_available":false}),
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn stipulated_loss_and_power_changes_remain_explicit() {
        let selection = json!({"scenarios":[
            {"scenario_manifest_sha256":"baseline","definition":{"model_kind":"stipulated_entry_loss","model_parameters":{"loss_lower_db":20,"loss_upper_db":20,"outdoor_power_dbm":-90}}},
            {"scenario_manifest_sha256":"alternative","definition":{"model_kind":"stipulated_entry_loss","model_parameters":{"loss_lower_db":30,"loss_upper_db":30,"outdoor_power_dbm":-100}}}],"canonical_rows":[]});
        let comparisons = comparison_rows(&selection, "baseline").unwrap();
        let alternative = comparisons
            .iter()
            .find(|r| r["alternative_scenario_manifest_sha256"] == "alternative")
            .unwrap();
        assert_eq!(
            alternative["changed_dimensions"],
            json!([
                {"dimension":"loss_lower_db","baseline":20,"alternative":30},
                {"dimension":"loss_upper_db","baseline":20,"alternative":30},
                {"dimension":"outdoor_power_dbm","baseline":-90,"alternative":-100}
            ])
        );
    }
    #[test]
    fn scenario_labels_preserve_declared_quantiles_and_stipulated_meaning() {
        let itu = json!({"model_kind":"itu_p2109_entry_loss","model_parameters":{"nonexceedance_probabilities":{"lower":0.01,"upper":0.99}}});
        let label = scenario_basis(&itu);
        assert!(label.contains("lower=0.01, upper=0.99"));
        assert!(!label.contains("P10"));
        let stipulated = json!({"model_kind":"stipulated_entry_loss","model_parameters":{"loss_lower_db":20,"loss_upper_db":20}});
        assert!(scenario_basis(&stipulated).contains("without a percentile interpretation"));
        let ordinal = json!({"model_kind":"ordinal_susceptibility","model_parameters":{"nonexceedance_probabilities":{"lower":0.1,"upper":0.9}}});
        assert!(scenario_basis(&ordinal).contains("not converted to dB"));
        assert!(!scenario_basis(&ordinal).contains("lower="));
    }
    #[test]
    fn html_and_markdown_keep_authored_markup_literal() {
        let attack = "<svg onload=alert(1)>[x](javascript:alert(1)) & \"quote\"";
        let escaped = html_text(attack);
        assert!(!escaped.contains("<svg"));
        assert!(escaped.contains("&lt;svg"));
        assert!(escaped.contains("&quot;quote&quot;"));
        let md = clean_text(attack);
        assert!(!md.contains("<svg"));
        assert!(!md.contains("](javascript:"));
    }
    #[test]
    fn map_paths_preserve_holes_and_reject_nonfinite_or_non_xy() {
        let geometry = json!({"type":"Polygon","coordinates":[[[0,0],[1,0],[1,1],[0,0]],[[0.2,0.2],[0.3,0.2],[0.2,0.3],[0.2,0.2]]]});
        let path = map_path(&geometry).unwrap();
        assert_eq!(path.matches('Z').count(), 2);
        let bad = json!({"type":"Polygon","coordinates":[[[0,0,1]]]});
        assert!(map_path(&bad).is_err());
    }
    #[test]
    fn numerical_reference_keeps_evaluated_denominator_explicit() {
        let complete = (60.0 * 0.8 + 40.0 * 0.2) / 100.0 * 100.0;
        let partial = 60.0 * 0.8 / 60.0 * 100.0;
        assert!((complete - 56.0_f64).abs() < 1e-12);
        assert!((partial - 80.0_f64).abs() < 1e-12);
        let row = json!({"calibrated_score":null,"calibrated_score_status":"not_applicable","evaluated_population_persons":60.0,"unevaluated_population_persons":40.0});
        assert_eq!(
            status_value(&row, "calibrated_score"),
            "unavailable (not_applicable)"
        );
    }
}

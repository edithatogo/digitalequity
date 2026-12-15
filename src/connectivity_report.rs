//! Portable, aggregate-only reports with explicit source-rights decisions.
use crate::{
    contracts,
    runtime::{Context, executable_sha256, sha256_file, sql_ident, sql_literal, sql_type},
};
use anyhow::{Context as _, Result, ensure};
use serde::Deserialize;
use serde_json::{Value, json};
use std::{collections::BTreeSet, fmt::Write as _, fs};

const NC_SA: &str = "https://creativecommons.org/licenses/by-nc-sa/4.0/";
const BY_SA: &str = "https://creativecommons.org/licenses/by-sa/4.0/";
const BY: &str = "https://creativecommons.org/licenses/by/4.0/";
const CC0: &str = "https://creativecommons.org/publicdomain/zero/1.0/";

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Parameters {
    title: String,
    research_question: String,
    population: String,
    period: String,
    #[serde(default)]
    export_geometry: bool,
    #[serde(default = "local_use")]
    use_scope: String,
    output_licence_url: Option<String>,
}
fn local_use() -> String {
    "local_review".into()
}

pub(crate) fn clean_text(value: &str) -> String {
    // These values are data inside Markdown headings, prose and table cells.
    // Preserve them as literal text in renderers that permit raw HTML, images
    // or links; canonical JSON and CSV keep their own original value/escaping.
    let mut output = String::with_capacity(value.len());
    for character in value.chars() {
        match character {
            '\r' | '\n' => output.push(' '),
            '&' => output.push_str("&amp;"),
            '<' => output.push_str("&lt;"),
            '>' => output.push_str("&gt;"),
            '\\' | '|' | '[' | ']' | '(' | ')' | '!' | '`' | '*' | '_' => {
                output.push('\\');
                output.push(character);
            }
            other => output.push(other),
        }
    }
    output
}
pub(crate) fn cell(value: &Value) -> String {
    match value {
        Value::Null => "unavailable".into(),
        Value::String(s) => clean_text(s),
        other => clean_text(&other.to_string()),
    }
}
pub(crate) fn csv_cell(value: &Value) -> String {
    if value.is_null() {
        return String::new();
    }
    let s = value
        .as_str()
        .map(str::to_owned)
        .unwrap_or_else(|| value.to_string());
    // CSV is intended to be opened in spreadsheet tools. Preserve formula-like
    // source text as literal text; the canonical JSON retains its exact value.
    let formula_prefix = ['=', '+', '-', '@', '＝', '＋', '－', '＠'];
    if value.is_string()
        && (s.starts_with(['\t', '\r', '\n'])
            || s.trim_start_matches(char::is_whitespace)
                .starts_with(formula_prefix))
    {
        format!("'{s}")
    } else {
        s
    }
}

fn licence_family(url: &str) -> &str {
    let url = url.trim_end_matches('/');
    for suffix in ["/legalcode.en", "/legalcode.txt", "/legalcode", "/deed.en"] {
        if let Some(base) = url.strip_suffix(suffix) {
            return base;
        }
    }
    url
}

fn rights(sources: &[Value], parameters: &Parameters) -> Result<Value> {
    source_licence_report(
        sources,
        &parameters.use_scope,
        parameters.export_geometry,
        parameters.output_licence_url.as_deref(),
    )
}

/// The qualified portable-export policy is shared unchanged by local reports.
/// Neither an aggregate CSV nor omission of geometry upgrades source rights.
pub(crate) fn source_licence_report(
    sources: &[Value],
    use_scope: &str,
    export_geometry: bool,
    output_licence: Option<&str>,
) -> Result<Value> {
    ensure!(
        !sources.is_empty(),
        "report requires admitted source receipts"
    );
    ensure!(
        matches!(
            use_scope,
            "local_review" | "noncommercial_research" | "permitted_redistribution"
        ),
        "unknown export use scope"
    );
    let redistribution = use_scope != "local_review";
    ensure!(
        redistribution || output_licence.is_none(),
        "a local report cannot grant an output redistribution licence"
    );
    ensure!(
        !export_geometry || redistribution,
        "geometry export requires an explicit redistribution purpose and licence"
    );
    if redistribution {
        ensure!(
            output_licence.is_some_and(|url| [CC0, BY, BY_SA, NC_SA].contains(&url)),
            "redistribution requires one of the qualified output licences"
        );
    }
    let mut entries = Vec::new();
    for source in sources {
        ensure!(
            source["reuse_status"] == "permitted",
            "report source does not permit analysis"
        );
        let attribution = source["attribution"].as_str().unwrap_or("").trim();
        ensure!(
            !attribution.is_empty(),
            "report source attribution is missing"
        );
        let licence = source["licence_url"].as_str();
        // Aggregate numeric exports carry source conditions too. Omitting
        // geometry never upgrades noncommercial, share-alike or unknown rights.
        if redistribution {
            let licence = licence_family(
                licence.context("redistribution requires an explicit source licence URL")?,
            );
            let output_licence = output_licence.unwrap();
            ensure!(
                !matches!(
                    source["redistribution_status"].as_str(),
                    Some("prohibited" | "unknown") | None
                ),
                "source redistribution is prohibited or unresolved"
            );
            if licence == licence_family(NC_SA) {
                ensure!(
                    use_scope == "noncommercial_research" && output_licence == NC_SA,
                    "CC BY-NC-SA exports require noncommercial research and the same output licence"
                );
            } else if licence == licence_family(BY_SA) {
                ensure!(
                    output_licence == BY_SA,
                    "incompatible share-alike output licence"
                );
                ensure!(
                    source["redistribution_status"] == "permitted",
                    "source redistribution requires separate review"
                );
            } else if licence == licence_family(CC0) {
                ensure!(
                    source["redistribution_status"] == "permitted",
                    "conditional source redistribution requires separate compatibility review"
                );
            } else if [
                licence_family(BY),
                "https://creativecommons.org/licenses/by/3.0/au",
                "https://creativecommons.org/licenses/by/2.5/au",
            ]
            .contains(&licence)
            {
                ensure!(
                    source["redistribution_status"] == "permitted",
                    "conditional source redistribution requires separate compatibility review"
                );
                ensure!(
                    output_licence != CC0,
                    "attribution conditions cannot be replaced with CC0"
                );
            } else {
                ensure!(
                    false,
                    "this source licence combination is not qualified for redistribution"
                );
            }
        }
        entries.push(json!({
            "source_release_id":source["source_release_id"],
            "publisher":source["publisher"], "licence_name":source["licence_name"],
            "licence_url":licence, "terms_sha256":source["terms_sha256"],
            "source_sha256":source["sha256"], "reference_period":source["reference_period"],
            "attribution":attribution, "reuse_status":source["reuse_status"],
            "redistribution_status":source["redistribution_status"],
            "limitations":source["limitations"]
        }));
    }
    entries.sort_by_key(|r| r["source_release_id"].as_str().unwrap().to_owned());
    Ok(json!({
        "policy":"track01-portable-export-v1", "use_scope":use_scope,
        "geometry_included":export_geometry,
        "output_licence_url":output_licence,
        "decision":if redistribution {"permitted_for_declared_use"} else {"local_report_no_redistribution_permission"},
        "sources":entries,
        "publication_performed":false,
        "scope":"Only files in this portable report directory; the parent canonical bundle remains a local audit artifact."
    }))
}

fn metric_name(id: &str) -> &str {
    match id {
        "observed_test_failure_fraction" => "Failure among jointly evaluable individual tests",
        "mean_tile_threshold_flag" => "Published tile-mean screening flag",
        "population_weighted_screening_exposure" => "Population-weighted screening exposure",
        "audit_nonalignment_length" => "Categorical audit non-alignment length",
        _ => "Unknown metric",
    }
}

fn uncertainty_label(row: &Value) -> String {
    if row["uncertainty_status"] == "available" {
        format!(
            "{}% interval [{}, {}]",
            row["confidence_level"].as_f64().unwrap() * 100.0,
            cell(&row["uncertainty_lower"]),
            cell(&row["uncertainty_upper"])
        )
    } else {
        cell(&row["uncertainty_status"])
    }
}

fn group_summaries(run: &Value) -> Vec<Value> {
    run["parameters"]["adapter_diagnostics"]["groups"]
        .as_array().into_iter().flatten().map(|group| {
            let context: Vec<Value> = group["native_context"].as_array().into_iter().flatten().map(|c| {
                let values: Vec<Value> = c["rows"].as_array().into_iter().flatten().map(|r| json!({
                    "source_release_id":r["source_release_id"],"class_code":r["class_code"],"class_label":r["class_label"],
                    "assigned_weight":r["assigned_weight"],"value":r["value"],"value_status":r["value_status"],"unit":r["unit"]
                })).collect();
                json!({"classification_id":c["classification_id"],"classification_version":c["classification_version"],
                    "variable_id":c["variable_id"],"definition_version":c["definition_version"],
                    "reference_period":c["reference_period"],"stratum_id":c["stratum_id"],
                    "status":c["status"],"values":values})
            }).collect();
            let coverage = &group["observation_coverage"];
            json!({"area":group["area"],"scenario_id":group["scenario_id"],"scenario_hash":group["scenario_hash"],
                "candidate_observations":group["candidate_observations"],"eligible_observations":group["eligible_observations"],
                "exclusion_counts":group["exclusion_counts"],"native_context":context,
                "observation_coverage":{"basis":coverage["basis"],"definition":coverage["definition"],
                    "fraction":coverage["fraction"],"observed_support_area_m2":coverage["observed_support_area_m2"],
                    "selected_area_m2":coverage["selected_area_m2"]}})
        }).collect()
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    ensure!(
        ctx.job.assets.is_empty(),
        "reports consume verified comparison dependencies, not new observations"
    );
    let p: Parameters = serde_json::from_value(ctx.job.parameters.clone())?;
    for (name, value) in [
        ("title", &p.title),
        ("research_question", &p.research_question),
        ("population", &p.population),
        ("period", &p.period),
    ] {
        ensure!(
            !value.trim().is_empty() && value.len() <= 2000,
            "report requires bounded nonempty {name}"
        );
    }
    let mut rows = contracts::rows(&ctx.bundle, "coverage_discrepancy").to_vec();
    ensure!(
        !rows.is_empty() && rows.len() <= 100_000,
        "report requires 1..100000 discrepancy rows"
    );
    rows.sort_by_key(|r| r["discrepancy_id"].as_str().unwrap().to_owned());
    let source_run_ids: BTreeSet<&str> =
        rows.iter().map(|r| r["run_id"].as_str().unwrap()).collect();
    let analysis_runs: Vec<Value> = source_run_ids
        .iter()
        .map(|id| {
            let run = contracts::rows(&ctx.bundle, "run_manifest")
                .iter()
                .find(|run| run["run_id"].as_str() == Some(*id))
                .context("producing comparison manifest is missing")?;
            Ok(json!({"run_id":id,"code_commit":run["code_commit"],
            "executable_sha256":run["parameters"]["executable_sha256"],
            "build_source_dirty":run["parameters"]["build_source_dirty"],
            "minimum_independent_units":run["parameters"]["minimum_independent_units"],
                "analysis_protocol_sha256":run["parameters"]["analysis_protocol_sha256"],
                "group_summaries":group_summaries(run),
            "uncertainty":run["parameters"]["uncertainty"],
            "random_seed":run["random_seed"],"contract_versions":run["contract_versions"]}))
        })
        .collect::<Result<_>>()?;
    let sources: Vec<Value> = contracts::rows(&ctx.bundle, "source_release")
        .iter()
        .filter(|r| {
            r["receipt_status"] == "verified_asset" && r["analysis_eligibility"] == "eligible"
        })
        .cloned()
        .collect();
    let licence_report = rights(&sources, &p)?;
    let directory = ctx.output.join("report");
    fs::create_dir(&directory)?;

    // Explicit policy-report allowlist. Raw test IDs, clusters, network device
    // identifiers and all observation geometries stay out of these files.
    let fields = [
        "discrepancy_id",
        "run_id",
        "source_release_id",
        "method_id",
        "method_version",
        "support_definition",
        "area_type",
        "area_code",
        "geography_version",
        "observed_start",
        "observed_end",
        "metric_id",
        "statistic_kind",
        "network_scope",
        "network_scope_id",
        "operator_id",
        "host_network_id",
        "network_sharing_group",
        "brand_id",
        "footprint_id",
        "technology",
        "technology_mode",
        "setting",
        "scenario_hash",
        "threshold_scenario",
        "value",
        "value_status",
        "unit",
        "numerator",
        "numerator_status",
        "evaluated_denominator",
        "evaluated_denominator_status",
        "unknown_denominator",
        "unknown_denominator_status",
        "total_denominator",
        "total_denominator_status",
        "denominator_unit",
        "denominator_definition",
        "n_observations",
        "n_observations_status",
        "n_tests",
        "n_tests_status",
        "n_devices",
        "n_devices_status",
        "n_independent_units",
        "n_independent_units_status",
        "coverage_regime",
        "coverage_source_release_id",
        "map_model_id",
        "map_reference_date",
        "max_time_gap_days",
        "native_resolution_m",
        "native_resolution_status",
        "native_resolution_description",
        "observation_coverage_fraction",
        "observation_coverage_fraction_status",
        "observation_coverage_basis",
        "observation_coverage_definition",
        "population_weighting_method",
        "population_reference_period",
        "stratum_id",
        "mmm_version",
        "irsd_version",
        "exclusion_counts",
        "uncertainty_method",
        "uncertainty_status",
        "uncertainty_lower",
        "uncertainty_lower_status",
        "uncertainty_upper",
        "uncertainty_upper_status",
        "confidence_level",
        "confidence_level_status",
    ];
    let csv_path = directory.join("coverage-discrepancy.csv");
    let mut csv = csv::WriterBuilder::new()
        .terminator(csv::Terminator::Any(b'\n'))
        .quote_style(csv::QuoteStyle::Always)
        .from_path(&csv_path)?;
    csv.write_record(fields)?;
    for row in &rows {
        csv.write_record(fields.iter().map(|field| csv_cell(&row[*field])))?;
    }
    csv.flush()?;

    let mut markdown = format!(
        "# {}\n\n## Question and scope\n\n{}\n\n**Population:** {}\n\n**Period:** {}\n\n",
        clean_text(&p.title),
        clean_text(&p.research_question),
        clean_text(&p.population),
        clean_text(&p.period)
    );
    markdown.push_str("The upload and latency thresholds are research screening scenarios. A published tile mean cannot establish the proportion of individual tests that met both thresholds. Missing RTT, carrier identity, measurement setting and independent sample counts remain unavailable.\n\n");
    markdown.push_str("## Results and denominators\n\nA tile flag of 1 means its published mean fails the declared scenario; 0 means it meets that mean scenario. Other metrics use the named denominator and unit. Unknown values are shown explicitly. The CSV contains all rows, measurement statuses and exclusion counts.\n\n");
    markdown.push_str("| Area and vintage | Metric | Scenario | Value | Evaluated denominator | Unknown denominator | Total denominator | Uncertainty |\n|---|---|---|---:|---:|---:|---:|---|\n");
    for row in rows.iter().take(100) {
        writeln!(
            markdown,
            "| {} {} ({}) | {} | {} | {} ({}) | {} {} | {} {} | {} {} | {} |",
            cell(&row["area_type"]),
            cell(&row["area_code"]),
            cell(&row["geography_version"]),
            metric_name(row["metric_id"].as_str().unwrap()),
            cell(&row["threshold_scenario"]["scenario_id"]),
            cell(&row["value"]),
            cell(&row["value_status"]),
            cell(&row["evaluated_denominator"]),
            cell(&row["denominator_unit"]),
            cell(&row["unknown_denominator"]),
            cell(&row["denominator_unit"]),
            cell(&row["total_denominator"]),
            cell(&row["denominator_unit"]),
            uncertainty_label(row)
        )?;
    }
    if rows.len() > 100 {
        writeln!(
            markdown,
            "\nShowing 100 of {} rows; the CSV contains every row.",
            rows.len()
        )?;
    }
    let scenarios: BTreeSet<String> = rows
        .iter()
        .map(|r| r["threshold_scenario"].to_string())
        .collect();
    markdown.push_str("\n## Scenario definitions\n\n");
    for scenario in scenarios {
        let s: Value = serde_json::from_str(&scenario)?;
        if s["interpretation"] == "not_applicable" {
            writeln!(
                markdown,
                "- **{}:** categorical audit evidence; no upload/latency threshold is applied.",
                cell(&s["scenario_id"])
            )?;
            continue;
        }
        writeln!(
            markdown,
            "- **{}:** upload {} {} Mbps; {} {} {} ms; latency context {}. Interpretation: {}.",
            cell(&s["scenario_id"]),
            cell(&s["upload"]["comparison"]),
            cell(&s["upload"]["threshold"]),
            cell(&s["latency_measure"]),
            cell(&s["latency"]["comparison"]),
            cell(&s["latency"]["threshold"]),
            cell(&s["latency_context"]),
            cell(&s["interpretation"])
        )?;
    }
    markdown.push_str("\n## Support, alignment and exclusions\n\n");
    let contexts: BTreeSet<String> = rows.iter().map(|r| json!({
        "network":r["network_scope"], "network_scope_id":r["network_scope_id"],
        "operator":r["operator_id"], "host_network":r["host_network_id"], "sharing_group":r["network_sharing_group"],
        "brand":r["brand_id"], "footprint":r["footprint_id"], "technology":r["technology"], "technology_mode":r["technology_mode"],
        "setting":r["setting"], "native_support":r["native_resolution_description"],
        "support_definition":r["support_definition"], "method_id":r["method_id"], "method_version":r["method_version"],
        "regime":r["coverage_regime"], "map_model":r["map_model_id"], "map_reference":r["map_reference_date"],
        "time_gap_days":r["max_time_gap_days"], "coverage_basis":r["observation_coverage_basis"],
        "coverage_definition":r["observation_coverage_definition"], "population_method":r["population_weighting_method"],
        "population_period":r["population_reference_period"], "mmm":r["mmm_version"], "irsd":r["irsd_version"],
    }).to_string()).collect();
    for context in contexts {
        let c: Value = serde_json::from_str(&context)?;
        writeln!(
            markdown,
            "- Method: {} ({}). Network scope identifier: {}. Operator: {}; host network: {}; sharing group: {}; brand: {}; footprint: {}; technology: {}; technology mode: {}. Support definition: {}.",
            cell(&c["method_id"]),
            cell(&c["method_version"]),
            cell(&c["network_scope_id"]),
            cell(&c["operator"]),
            cell(&c["host_network"]),
            cell(&c["sharing_group"]),
            cell(&c["brand"]),
            cell(&c["footprint"]),
            cell(&c["technology"]),
            cell(&c["technology_mode"]),
            cell(&c["support_definition"])
        )?;
        writeln!(
            markdown,
            "- Network: {}; setting: {}. Native support: {}. Coverage regime: {}; model: {}; reference date: {}; permitted time gap: {} days. Observation coverage: {} ({}). Population weighting: {}; population reference: {}. MMM version: {}; IRSD version: {}.",
            cell(&c["network"]),
            cell(&c["setting"]),
            cell(&c["native_support"]),
            cell(&c["regime"]),
            cell(&c["map_model"]),
            cell(&c["map_reference"]),
            cell(&c["time_gap_days"]),
            cell(&c["coverage_definition"]),
            cell(&c["coverage_basis"]),
            cell(&c["population_method"]),
            cell(&c["population_period"]),
            cell(&c["mmm"]),
            cell(&c["irsd"])
        )?;
    }
    markdown.push_str("\nExclusions retain their reason and are not reclassified as successful tests. Geographic observation coverage is distinct from the fraction of residents with usable evidence. Coverage regimes are kept separate: publication after a regulatory change does not change a map's original reference regime. Uniform allocation within a population polygon is an ecological approximation, and no measurement inherits finer native resolution from an area overlay.\n\n");
    let exclusions: BTreeSet<String> = rows
        .iter()
        .map(|r| r["exclusion_counts"].to_string())
        .collect();
    for counts in exclusions {
        writeln!(
            markdown,
            "- Recorded row-level exclusion counts: `{counts}`."
        )?;
    }
    markdown.push_str("\n### Candidate exclusions by reporting group\n\nThese counts include excluded candidates that produced no tile row. The CSV's exclusion counts describe each emitted row: a retained tile has zero row-level exclusions even when its reporting group has excluded candidates. Group counts below retain their area, scenario and producing run.\n\n");
    let mut has_groups = false;
    for run in &analysis_runs {
        for group in run["group_summaries"].as_array().unwrap() {
            has_groups = true;
            writeln!(
                markdown,
                "- **{} / {}** (analysis run {}): candidates **{}**, eligible **{}**; exclusion counts {}.",
                cell(&group["area"]),
                cell(&group["scenario_id"]),
                cell(&run["run_id"]),
                cell(&group["candidate_observations"]),
                cell(&group["eligible_observations"]),
                cell(&group["exclusion_counts"])
            )?;
        }
    }
    if !has_groups {
        markdown
            .push_str("No producing-run group exclusion diagnostic is available for this input.\n");
    }
    markdown.push_str("\n## Reporting-area observation support and native context\n\nGeographic support measures the union of admitted source geometries within the reporting-area polygon. It is separate from the fraction of tests that meet a threshold, population exposure, and each tile's coverage of its own support. It does not establish mobile reception outside measured support.\n\n");
    let mut group_contexts = BTreeSet::new();
    for run in &analysis_runs {
        for group in run["group_summaries"].as_array().unwrap() {
            group_contexts.insert(
                json!({"area":group["area"],"coverage":group["observation_coverage"],
                "native_context":group["native_context"]})
                .to_string(),
            );
        }
    }
    if group_contexts.is_empty() {
        markdown.push_str("No group-level geographic-support or native-context diagnostic is available for this input.\n\n");
    }
    for group in group_contexts {
        let group: Value = serde_json::from_str(&group)?;
        let coverage = &group["coverage"];
        let percent = coverage["fraction"]
            .as_f64()
            .map(|x| format!("{:.2}%", x * 100.0))
            .unwrap_or_else(|| "unavailable".into());
        writeln!(
            markdown,
            "- **{}:** observation-support fraction **{}**; observed support area **{} m²** of reporting-area polygon **{} m²**. Definition: {}.",
            cell(&group["area"]),
            percent,
            cell(&coverage["observed_support_area_m2"]),
            cell(&coverage["selected_area_m2"]),
            cell(&coverage["definition"])
        )?;
        for context in group["native_context"].as_array().unwrap() {
            let name = if context["classification_id"].is_string() {
                &context["classification_id"]
            } else {
                &context["variable_id"]
            };
            let version = if context["classification_version"].is_string() {
                &context["classification_version"]
            } else {
                &context["definition_version"]
            };
            writeln!(
                markdown,
                "- Native context for {}: **{}**, version {}, reference period {}; status **{}**; values {}.",
                cell(&group["area"]),
                cell(name),
                cell(version),
                cell(&context["reference_period"]),
                cell(&context["status"]),
                context["values"]
            )?;
        }
    }
    markdown.push_str("\n## Uncertainty and unavailable evidence\n\nCluster intervals resample complete declared independent location/time clusters. The minimum independent-support requirement, seed, resample count and confidence level are fixed in the producing job. Tests within one cluster do not create additional independent units. Published tile means and test/device counts alone do not supply individual-test variance; their intervals remain unavailable. Device counts from different tiles or quarters are not added into a distinct-person or independent-unit count.\n\n");
    for run in &analysis_runs {
        writeln!(
            markdown,
            "- Analysis run {}: minimum independent units **{}**; uncertainty configuration {}; random seed **{}**. Code commit {}; executable SHA-256 {}.\n",
            cell(&run["run_id"]),
            cell(&run["minimum_independent_units"]),
            cell(&run["uncertainty"]),
            cell(&run["random_seed"]),
            cell(&run["code_commit"]),
            cell(&run["executable_sha256"])
        )?;
    }
    markdown.push_str("The first admitted empirical adapter is the public Ookla mobile quarterly release. Its carrier identity and exact RTT semantics are unresolved; a separate source-latency mean scenario cannot be labelled an RTT result. Audit, M-Lab and OpenCellID provider-specific imports remain separate follow-ons. Categorical audit lengths, coarse regional measurements and location-only cell records cannot establish individual throughput success.\n\n");
    markdown.push_str("## Attribution and export conditions\n\n");
    writeln!(
        markdown,
        "Use scope: **{}**. Geometry included: **{}**. Output licence: **{}**. This run did not publish data to any external service.\n",
        p.use_scope,
        p.export_geometry,
        p.output_licence_url
            .as_deref()
            .unwrap_or("not granted for redistribution by this local report")
    )?;
    for entry in licence_report["sources"].as_array().unwrap() {
        writeln!(
            markdown,
            "- **{}:** {}. Licence: {}. Redistribution status: {}. Source limitations: {}.",
            cell(&entry["source_release_id"]),
            cell(&entry["attribution"]),
            cell(&entry["licence_url"]),
            cell(&entry["redistribution_status"]),
            cell(&entry["limitations"])
        )?;
    }
    markdown.push_str("\nOnly this `report/` directory is the portable policy report. The parent bundle contains the local analytical audit trail and is not included in the policy export. Individual test identifiers, cluster identifiers and exact personal test locations are excluded from the report.\n");
    fs::write(directory.join("report.md"), markdown)?;
    fs::write(
        directory.join("source-licences.json"),
        serde_json::to_vec_pretty(&licence_report)?,
    )?;

    if p.export_geometry {
        let temporary = ctx.output.join("report-export.rows.json");
        fs::write(&temporary, serde_json::to_vec(&rows)?)?;
        let properties = contracts::schema()["$defs"]["coverage_discrepancy"]["properties"]
            .as_object()
            .unwrap();
        let columns = properties
            .iter()
            .map(|(name, s)| format!("{}:{}", sql_literal(name), sql_literal(&sql_type(s))))
            .collect::<Vec<_>>()
            .join(",");
        let projection = properties
            .keys()
            .map(|name| {
                if name == "geometry" {
                    "from_hex(geometry) AS geometry".into()
                } else {
                    sql_ident(name)
                }
            })
            .collect::<Vec<String>>()
            .join(",");
        let output = directory.join("coverage-discrepancy.parquet");
        let geo = contracts::geo("coverage_discrepancy")
            .context("discrepancy geometry metadata missing")?;
        ctx.execute(&format!("COPY (SELECT {projection} FROM read_json({},format='array',columns={{{columns}}}) ORDER BY discrepancy_id) TO {} (FORMAT PARQUET,COMPRESSION ZSTD,KV_METADATA {{geo:{}}});",
            sql_literal(&temporary.to_string_lossy()),sql_literal(&output.to_string_lossy()),sql_literal(&geo.to_string())))?;
        let count = ctx.query(&format!(
            "SELECT count(*) AS n FROM read_parquet({});",
            sql_literal(&output.to_string_lossy())
        ))?;
        ensure!(
            count[0]["n"].as_u64() == Some(rows.len() as u64),
            "export row count changed"
        );
        fs::remove_file(temporary)?;
    }
    let mut artifacts = Vec::new();
    for path in [
        "report.md",
        "coverage-discrepancy.csv",
        "source-licences.json",
        "coverage-discrepancy.parquet",
    ] {
        let file = directory.join(path);
        if file.exists() {
            artifacts.push(json!({"path":path,"sha256":sha256_file(&file)?}));
        }
    }
    let manifest = json!({"schema_version":"track01-portable-report-1","report_run_id":ctx.run_id,
        "executable_sha256":executable_sha256()?,"code_commit":env!("DHE_BUILD_COMMIT"),
        "source_run_ids":source_run_ids,"analysis_runs":analysis_runs,"row_count":rows.len(),"files":artifacts,
        "source_licence_report":licence_report,"excluded_personal_fields":["observation_id","source_record_id","cluster_id","individual_test_geometry"],
        "canonical_crs":"EPSG:7844 XY","geometry_included":p.export_geometry,"network_mode":"offline",
        "csv_text_policy":"All fields quoted; formula-like or leading-control text is prefixed with an apostrophe. Canonical values are unchanged. Spreadsheet editing/re-saving is outside this qualification."});
    fs::write(
        directory.join("manifest.json"),
        serde_json::to_vec_pretty(&manifest)?,
    )?;
    let n = rows.len();
    ctx.write_table("coverage_discrepancy", rows)?;
    Ok(
        json!({"report_directory":"report","rows":n,"geometry_included":p.export_geometry,
        "portable_manifest":"report/manifest.json","source_licence_decision":manifest["source_licence_report"]["decision"],
        "row_provenance":"preserved from producing comparison; report performs no new estimation"}),
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn markdown_source_text_is_not_active_html_or_link_markup() {
        assert_eq!(
            clean_text("<svg onload=\"alert(1)\">x</svg> & [x](javascript:1)"),
            "&lt;svg onload=\"alert\\(1\\)\"&gt;x&lt;/svg&gt; &amp; \\[x\\]\\(javascript:1\\)"
        );
        assert_eq!(
            clean_text("![remote](https://example.invalid/x) `literal` *text* _text_"),
            "\\!\\[remote\\]\\(https://example.invalid/x\\) \\`literal\\` \\*text\\* \\_text\\_"
        );
        assert_eq!(clean_text("A\r\nB|C"), "A  B\\|C");
        assert_eq!(clean_text("Plain 94 persons"), "Plain 94 persons");
        assert_eq!(clean_text("&#60;svg&#62;"), "&amp;#60;svg&amp;#62;");
    }

    #[test]
    fn structured_markdown_cells_cannot_reintroduce_raw_markup() {
        let value = json!({"source":"<svg>x</svg>","label":"[x](javascript:1)"});
        let rendered = cell(&value);
        assert!(!rendered.contains('<'));
        assert!(rendered.contains("&lt;svg&gt;"));
        assert!(rendered.contains("\\[x\\]\\(javascript:1\\)"));
        assert_eq!(value["source"], "<svg>x</svg>");
        assert_eq!(csv_cell(&json!("[x](javascript:1)")), "[x](javascript:1)");
    }
    fn source(licence: &str, status: &str) -> Value {
        json!({"source_release_id":"s","licence_url":licence,"reuse_status":"permitted","redistribution_status":status,"attribution":"Publisher"})
    }
    fn parameters() -> Parameters {
        Parameters {
            title: "t".into(),
            research_question: "q".into(),
            population: "p".into(),
            period: "2025Q1".into(),
            export_geometry: true,
            use_scope: "noncommercial_research".into(),
            output_licence_url: Some(NC_SA.into()),
        }
    }
    #[test]
    fn qualified_noncommercial_sharealike_export_retains_conditions() {
        let r = rights(&[source(NC_SA, "conditional")], &parameters()).unwrap();
        assert_eq!(r["decision"], "permitted_for_declared_use");
    }
    #[test]
    fn unknown_redistribution_is_not_permission() {
        assert!(rights(&[source(NC_SA, "unknown")], &parameters()).is_err());
    }
    #[test]
    fn noncommercial_source_cannot_gain_general_redistribution() {
        let mut p = parameters();
        p.use_scope = "permitted_redistribution".into();
        assert!(rights(&[source(NC_SA, "conditional")], &p).is_err());
    }
    #[test]
    fn incompatible_sharealike_licences_are_rejected() {
        assert!(
            rights(
                &[source(NC_SA, "conditional"), source(BY_SA, "permitted")],
                &parameters()
            )
            .is_err()
        );
    }
    #[test]
    fn local_report_omits_geometry_and_does_not_grant_rights() {
        let mut p = parameters();
        p.export_geometry = false;
        p.use_scope = local_use();
        p.output_licence_url = None;
        let r = rights(&[source(NC_SA, "unknown")], &p).unwrap();
        assert_eq!(r["decision"], "local_report_no_redistribution_permission");
    }
    #[test]
    fn omitting_geometry_cannot_bypass_numeric_export_conditions() {
        let mut p = parameters();
        p.export_geometry = false;
        p.use_scope = "permitted_redistribution".into();
        p.output_licence_url = Some(CC0.into());
        assert!(rights(&[source(NC_SA, "conditional")], &p).is_err());
    }
    #[test]
    fn local_review_cannot_assert_an_output_licence() {
        let mut p = parameters();
        p.export_geometry = false;
        p.use_scope = local_use();
        assert!(rights(&[source(NC_SA, "conditional")], &p).is_err());
    }
    #[test]
    fn attribution_cannot_be_relicensed_as_cc0() {
        let mut p = parameters();
        p.output_licence_url = Some(CC0.into());
        assert!(rights(&[source(BY, "permitted")], &p).is_err());
    }
    #[test]
    fn unfamiliar_licences_do_not_gain_export_approval() {
        assert!(
            rights(
                &[source("https://example.invalid/terms", "permitted")],
                &parameters()
            )
            .is_err()
        );
        assert!(
            rights(
                &[source(
                    "https://creativecommons.org/licenses/by-nd/4.0/",
                    "permitted"
                )],
                &parameters()
            )
            .is_err()
        );
    }
    #[test]
    fn spreadsheet_formula_prefixes_remain_literal_text() {
        for value in [
            "=SUM(1,2)",
            "+x",
            "-x",
            "@x",
            "\t=x",
            "\r=x",
            "\n=1+1",
            "＝1+1",
            "＋x",
            "－x",
            "＠x",
            "  =1+1",
        ] {
            assert_eq!(csv_cell(&json!(value)), format!("'{value}"));
        }
        assert_eq!(csv_cell(&json!(-1)), "-1");
        assert_eq!(csv_cell(&Value::Null), "");
    }
}

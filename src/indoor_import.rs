//! Bounded, offline building and terrain admission. Original pixels and source
//! records remain evidence; neither footprints nor elevation imply occupancy,
//! construction materials, a serving cell or indoor service performance.
use crate::{
    contracts,
    runtime::{Context, FileRef, run_tool, sha256_bytes, sha256_file, sql_literal},
};
use anyhow::{Context as _, Result, ensure};
use serde::Deserialize;
use serde_json::{Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
    io::{BufRead, BufReader, BufWriter, Read, Write},
    path::{Path, PathBuf},
    process::{Command, Stdio},
};

const ADAPTER: &str = "microsoft_global_ga_srtm_v1";
const MS_SHA: &str = "373b12967765a5f18a3a5d5b159711c0141acdb54a5c05bb740d4952dbc36796";
const GA_SHA: &str = "fab65428a016413605f18634bace748ccb886b362bdb4f7bd9077670dde92f77";
const MS_RECEIPT: &str = include_str!("../fixtures/indoor-import/qualified-microsoft-receipt.json");
const GA_RECEIPT: &str = include_str!("../fixtures/indoor-import/qualified-srtm-receipt.json");
const LIMITATIONS: &str = "Complete selection of a pinned source is not a complete physical-building census or population cohort. Unknown capture, material, residential probability and confidence remain unknown. Exact encoded duplicates are retained; overlapping footprints require union in downstream allocation. Coarse historical DEM is context, not roof DSM, line of sight, serving-cell evidence or empirical indoor performance. Approximate WGS84/GDA2020 operation accuracy is not source positional accuracy.";

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Selection {
    bbox_xy: [f64; 4],
    bbox_crs: String,
    method: String,
    subset: FileRef,
    record_index: FileRef,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Parameters {
    adapter: String,
    source_record_count: usize,
    max_source_records: usize,
    max_selected_records: usize,
    max_uncompressed_bytes: u64,
    max_raster_pixels: usize,
    building_selection: Selection,
    coordinate_operation: String,
    operation_accuracy_m: f64,
    operation_ballpark: bool,
    operation_evidence: String,
}

fn receipt(receipt: &Value, family: &str) -> Result<()> {
    if receipt["access_status"] == "synthetic" {
        let hash = receipt["sha256"].as_str().context("source hash absent")?;
        let source = format!("SYNTHETIC_INDOOR_{}", family.to_ascii_uppercase());
        ensure!(
            hash != MS_SHA && hash != GA_SHA,
            "public source bytes cannot be relabelled synthetic"
        );
        ensure!(
            hash.len() == 64
                && receipt["source_id"] == source
                && receipt["source_release_id"] == format!("{source}_{}", &hash[..16]),
            "synthetic indoor source identity must remain explicitly synthetic"
        );
        ensure!(
            receipt["source_crs"] == "EPSG:4326"
                && receipt["period_type"] == "unknown"
                && receipt["date_precision"] == "unknown"
                && receipt["published_at"].is_null()
                && receipt["observed_start"].is_null()
                && receipt["observed_end"].is_null(),
            "synthetic source requires qualified CRS and unknown capture/publication"
        );
    } else {
        let expected = contracts::parse_json(if family == "buildings" {
            MS_RECEIPT
        } else {
            GA_RECEIPT
        })?;
        ensure!(
            receipt == &expected,
            "qualified public {family} receipt changed"
        );
    }
    Ok(())
}

fn optional_measure(props: &Value, name: &str) -> Result<Option<f64>> {
    let value = props
        .get(name)
        .with_context(|| format!("source {name} property missing"))?;
    if value.is_null() {
        return Ok(None);
    }
    let n = value
        .as_f64()
        .with_context(|| format!("source {name} must be number or null"))?;
    ensure!(n.is_finite(), "source {name} must be finite");
    if n == -1.0 {
        return Ok(None);
    }
    ensure!(
        n >= 0.0 && (name != "confidence" || n <= 1.0),
        "unqualified {name} sentinel or range"
    );
    Ok(Some(n))
}

/// Inspect encoding before GDAL can close a ring or drop an ordinate. Native
/// geometry functions remain authoritative for topology and the selection.
fn raw_geometry(g: &Value) -> Result<(&'static str, Option<[f64; 4]>)> {
    if g.is_null() {
        return Ok(("missing_geometry", None));
    }
    let object = g
        .as_object()
        .context("source geometry must be object or null")?;
    ensure!(
        object.len() == 2 && object.contains_key("type") && object.contains_key("coordinates"),
        "unqualified geometry fields"
    );
    let polygons: Vec<&Value> = match g["type"].as_str() {
        Some("Polygon") => vec![&g["coordinates"]],
        Some("MultiPolygon") => g["coordinates"]
            .as_array()
            .context("invalid multipolygon encoding")?
            .iter()
            .collect(),
        _ => return Ok(("unsupported_geometry", None)),
    };
    if polygons.is_empty() {
        return Ok(("empty_geometry", None));
    }
    let mut bounds = [
        f64::INFINITY,
        f64::INFINITY,
        f64::NEG_INFINITY,
        f64::NEG_INFINITY,
    ];
    for polygon in polygons {
        let rings = polygon.as_array().context("polygon rings must be arrays")?;
        if rings.is_empty() {
            return Ok(("empty_geometry", None));
        }
        for ring in rings {
            let xy = ring.as_array().context("ring must be an array")?;
            if xy.len() < 4 || xy.first() != xy.last() {
                return Ok(("invalid_geometry_encoding", None));
            }
            for point in xy {
                let ordinates = point.as_array().context("coordinate must be an array")?;
                if ordinates.len() != 2 {
                    return Ok(("unsupported_dimensions", None));
                }
                let x = ordinates[0].as_f64().context("longitude must be numeric")?;
                let y = ordinates[1].as_f64().context("latitude must be numeric")?;
                if !x.is_finite()
                    || !y.is_finite()
                    || !(93.0..=174.0).contains(&x)
                    || !(-61.0..=-8.0).contains(&y)
                {
                    return Ok(("invalid_coordinates", None));
                }
                bounds[0] = bounds[0].min(x);
                bounds[1] = bounds[1].min(y);
                bounds[2] = bounds[2].max(x);
                bounds[3] = bounds[3].max(y);
            }
        }
    }
    Ok(("native_candidate", Some(bounds)))
}

fn intersects(a: [f64; 4], b: [f64; 4]) -> bool {
    a[0] <= b[2] && a[2] >= b[0] && a[1] <= b[3] && a[3] >= b[1]
}

struct Record {
    index: usize,
    hash: String,
    properties: Value,
    raw_geometry_status: &'static str,
    selected_bytes: Option<Vec<u8>>,
    selected_geometry: Option<Value>,
}

fn stream_source(
    ctx: &Context,
    p: &Parameters,
    path: &Path,
    native: &Path,
) -> Result<(Vec<Record>, u64, usize)> {
    let errors = ctx.output.join("gzip-errors.txt");
    let mut child = Command::new(ctx.tool("gzip")?)
        .args(["-dc", "--"])
        .arg(path)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(fs::File::create(&errors)?)
        .env("LC_ALL", "C")
        .spawn()
        .context("start bounded gzip decoder")?;
    let result = (|| -> Result<(Vec<Record>, u64, usize)> {
        let reader = child.stdout.take().context("decoder stdout missing")?;
        // take() bounds even a malformed single line before read_until allocates.
        let mut reader = BufReader::new(reader.take(p.max_uncompressed_bytes + 1));
        let mut output = BufWriter::new(fs::File::create(native)?);
        output.write_all(b"{\"type\":\"FeatureCollection\",\"features\":[")?;
        let mut bytes = 0_u64;
        let mut candidates = 0_usize;
        let mut records = Vec::new();
        loop {
            let mut line = Vec::new();
            let n = reader.read_until(b'\n', &mut line)?;
            if n == 0 {
                break;
            }
            bytes += n as u64;
            ensure!(
                bytes <= p.max_uncompressed_bytes,
                "decompression exceeds declared byte bound"
            );
            ensure!(
                records.len() < p.max_source_records,
                "source exceeds declared record bound"
            );
            ensure!(
                line.last() == Some(&b'\n') && !line.iter().all(u8::is_ascii_whitespace),
                "source record must be nonblank newline-terminated GeoJSON"
            );
            let feature = contracts::parse_json(std::str::from_utf8(&line)?)?;
            let obj = feature
                .as_object()
                .context("source feature must be an object")?;
            ensure!(
                obj.len() == 3
                    && feature["type"] == "Feature"
                    && obj.contains_key("geometry")
                    && obj.contains_key("properties"),
                "unqualified source feature shape"
            );
            ensure!(
                feature["properties"]
                    .as_object()
                    .is_some_and(|x| x.len() == 2
                        && x.contains_key("height")
                        && x.contains_key("confidence")),
                "source property dictionary changed"
            );
            optional_measure(&feature["properties"], "height")?;
            optional_measure(&feature["properties"], "confidence")?;
            let index = records.len() + 1;
            let (status, bounds) = raw_geometry(&feature["geometry"])?;
            let selected = bounds.is_some_and(|b| intersects(b, p.building_selection.bbox_xy));
            if status == "native_candidate" {
                if candidates > 0 {
                    output.write_all(b",")?;
                }
                serde_json::to_writer(
                    &mut output,
                    &json!({"type":"Feature","properties":{"line_id":index},"geometry":feature["geometry"]}),
                )?;
                candidates += 1;
            }
            records.push(Record {
                index,
                hash: sha256_bytes(&line),
                properties: feature["properties"].clone(),
                raw_geometry_status: status,
                selected_bytes: selected.then_some(line),
                selected_geometry: selected.then(|| feature["geometry"].clone()),
            });
        }
        output.write_all(b"]}")?;
        output.flush()?;
        ensure!(
            records.len() == p.source_record_count,
            "complete source record count differs from declaration"
        );
        Ok((records, bytes, candidates))
    })();
    if result.is_err() {
        // Every early error, including a bound violation, stops and reaps the
        // decoder so a rejected job cannot leave a blocked pipe or child.
        let _ = child.kill();
        let _ = child.wait();
        return result;
    }
    let exit = child.wait()?;
    ensure!(
        exit.success(),
        "gzip decoder CRC/stream failure: {}",
        fs::read_to_string(errors)?
    );
    result
}

fn native_rows(
    ctx: &Context,
    path: &Path,
    bbox: Option<[f64; 4]>,
) -> Result<BTreeMap<usize, Value>> {
    let filter = bbox.map(|b| format!(" WHERE ST_XMin(geom)<={} AND ST_XMax(geom)>={} AND ST_YMin(geom)<={} AND ST_YMax(geom)>={}",b[2],b[0],b[3],b[1])).unwrap_or_default();
    let result = ctx.query(&format!("SELECT line_id, ST_GeometryType(geom)::VARCHAR AS geometry_type, ST_IsValid(geom) AS valid, ST_IsEmpty(geom) AS empty, ST_HasZ(geom) AS has_z, ST_HasM(geom) AS has_m, ST_NPoints(geom) AS points, lower(hex(ST_AsWKB(geom))) AS geometry FROM ST_Read({}){filter} ORDER BY line_id;", sql_literal(&path.to_string_lossy())))?;
    let mut rows = BTreeMap::new();
    for r in result {
        let id = r["line_id"]
            .as_u64()
            .context("native source line identity lost")? as usize;
        ensure!(
            rows.insert(id, r).is_none(),
            "native reader duplicated source identity"
        );
    }
    Ok(rows)
}

fn valid(row: &Value) -> bool {
    row["valid"] == true
        && row["empty"] == false
        && row["has_z"] == false
        && row["has_m"] == false
        && matches!(
            row["geometry_type"].as_str(),
            Some("POLYGON" | "MULTIPOLYGON")
        )
}

fn native_metadata(ctx: &Context, path: &Path, crs: u64) -> Result<Value> {
    let value = contracts::parse_json(&run_tool(
        ctx.tool("ogrinfo")?,
        &[
            "-ro".into(),
            "-so".into(),
            "-al".into(),
            "-json".into(),
            path.to_string_lossy().into_owned(),
        ],
        None,
    )?)?;
    ensure!(
        value["layers"].as_array().is_some_and(|a| a.len() == 1)
            && value["layers"][0]["geometryFields"][0]["coordinateSystem"]["projjson"]["id"]
                == json!({"authority":"EPSG","code":crs}),
        "native vector CRS differs from declared operation"
    );
    Ok(value)
}

fn transform(ctx: &Context, input: &Path, output: &Path) -> Result<Value> {
    native_metadata(ctx, input, 4326)?;
    run_tool(
        ctx.tool("ogr2ogr")?,
        &[
            "-f".into(),
            "GPKG".into(),
            "-nln".into(),
            "features".into(),
            "-nlt".into(),
            "PROMOTE_TO_MULTI".into(),
            "-s_srs".into(),
            "EPSG:4326".into(),
            "-t_srs".into(),
            "EPSG:7844".into(),
            "-ct".into(),
            "+proj=noop".into(),
            output.to_string_lossy().into_owned(),
            input.to_string_lossy().into_owned(),
        ],
        None,
    )?;
    native_metadata(ctx, output, 7844)
}

fn snapshot(ctx: &Context, file: &FileRef, name: &str, maximum: u64) -> Result<(PathBuf, Value)> {
    let file = ctx.resolve_parameter_file(file)?;
    ensure!(
        fs::metadata(&file.path)?.len() <= maximum,
        "selection artifact exceeds byte bound"
    );
    let relative = format!("artifacts/{name}");
    let target = ctx.output.join(&relative);
    fs::copy(&file.path, &target)?;
    ensure!(
        sha256_file(&target)? == file.sha256,
        "selection artifact changed while copied"
    );
    Ok((
        target,
        json!({"original_path":file.path,"sha256":file.sha256,"local_path":relative}),
    ))
}

fn verify_selection(
    ctx: &Context,
    p: &Parameters,
    records: &[Record],
    selected: &BTreeMap<usize, Value>,
    source_sha: &str,
) -> Result<Value> {
    ensure!(
        selected.len() <= p.max_selected_records,
        "selected records exceed declared bound"
    );
    let structural: BTreeSet<usize> = records
        .iter()
        .filter(|r| r.selected_bytes.is_some())
        .map(|r| r.index)
        .collect();
    ensure!(
        structural == selected.keys().copied().collect(),
        "native selection differs from complete original source envelopes"
    );
    let (subset, subset_receipt) = snapshot(
        ctx,
        &p.building_selection.subset,
        "selected.geojsonl",
        p.max_uncompressed_bytes,
    )?;
    let (index, index_receipt) = snapshot(
        ctx,
        &p.building_selection.record_index,
        "record-index.json",
        64 * 1024 * 1024,
    )?;
    let index = contracts::read_json(&index)?;
    ensure!(
        index["selection_bbox_xy"] == json!(p.building_selection.bbox_xy),
        "selection index domain mismatch"
    );
    let entries = index["records"]
        .as_array()
        .context("record index entries absent")?;
    ensure!(
        entries.len() == selected.len(),
        "selection index must enumerate every selected source record exactly once"
    );
    let mut expected = Vec::new();
    for (entry, &i) in entries.iter().zip(selected.keys()) {
        let r = &records[i - 1];
        ensure!(
            entry["source_line_number_1_based"] == i
                && entry["source_record_key"] == format!("sha256:{source_sha}:line:{i}")
                && entry["original_record_sha256"] == r.hash,
            "selection index has stale, changed, repeated or reordered original identity"
        );
        expected.extend_from_slice(r.selected_bytes.as_ref().unwrap());
    }
    ensure!(
        fs::read(subset)? == expected,
        "selected derivative differs from original record bytes"
    );
    Ok(
        json!({"subset":subset_receipt,"record_index":index_receipt,"selected_records":selected.len(),
        "original_record_bytes_verified":true,"complete_native_selection_verified":true}),
    )
}

fn rectangle(b: [f64; 4]) -> Value {
    json!({"type":"Polygon","coordinates":[[[b[0],b[1]],[b[2],b[1]],[b[2],b[3]],[b[0],b[3]],[b[0],b[1]]]]})
}

fn normalized_rectangle(ctx: &Context, name: &str, bounds: [f64; 4]) -> Result<(String, Value)> {
    let input = ctx.output.join(format!("{name}.geojson"));
    let output = ctx.output.join(format!("{name}.gpkg"));
    fs::write(
        &input,
        serde_json::to_vec(
            &json!({"type":"FeatureCollection","features":[{"type":"Feature","properties":{"line_id":1},"geometry":rectangle(bounds)}]}),
        )?,
    )?;
    let metadata = transform(ctx, &input, &output)?;
    let rows = native_rows(ctx, &output, None)?;
    ensure!(
        rows.len() == 1 && valid(&rows[&1]),
        "native rectangle normalization failed"
    );
    Ok((rows[&1]["geometry"].as_str().unwrap().to_owned(), metadata))
}

fn raster_options() -> Vec<String> {
    [
        "-if",
        "GTiff",
        "-oo",
        "GEOREF_SOURCES=INTERNAL",
        "--config",
        "GDAL_PAM_ENABLED",
        "NO",
        "--config",
        "GDAL_DISABLE_READDIR_ON_OPEN",
        "EMPTY_DIR",
    ]
    .iter()
    .map(|s| s.to_string())
    .collect()
}

fn xyz(path: &Path, count: usize) -> Result<Vec<[f64; 3]>> {
    let mut rows = Vec::with_capacity(count);
    for line in BufReader::new(fs::File::open(path)?).lines() {
        ensure!(
            rows.len() < count,
            "native raster export exceeds declared grid"
        );
        let values = line?
            .split_whitespace()
            .map(str::parse::<f64>)
            .collect::<std::result::Result<Vec<_>, _>>()?;
        ensure!(
            values.len() == 3 && values[0].is_finite() && values[1].is_finite(),
            "native XYZ structure invalid"
        );
        rows.push([values[0], values[1], values[2]]);
    }
    ensure!(
        rows.len() == count,
        "native raster export grid is incomplete"
    );
    Ok(rows)
}

fn import_raster(ctx: &mut Context, p: &Parameters) -> Result<(Value, Value)> {
    let asset = ctx.asset("terrain_original")?.clone();
    let hash = asset.receipt["sha256"].as_str().unwrap();
    ensure!(
        !PathBuf::from(format!("{}.msk", asset.path.display())).exists(),
        "external raster masks are not admitted"
    );
    let relative = format!("rasters/{hash}.tif");
    let local = ctx.output.join(&relative);
    fs::copy(&asset.path, &local)?;
    ensure!(sha256_file(&local)? == hash, "terrain changed while copied");
    let mut options = raster_options();
    options.push("-json".into());
    options.push(local.to_string_lossy().into_owned());
    let mut metadata = contracts::parse_json(&run_tool(ctx.tool("gdalinfo")?, &options, None)?)?;
    ensure!(
        metadata["driverShortName"] == "GTiff" && metadata["files"] == json!([local]),
        "self-contained GTiff required"
    );
    ensure!(
        metadata["stac"]["proj:epsg"] == 4326
            && metadata["stac"]["proj:projjson"]["id"] == json!({"authority":"EPSG","code":4326}),
        "raster native horizontal CRS must be qualified EPSG:4326"
    );
    let width = metadata["size"][0]
        .as_u64()
        .context("raster width missing")? as usize;
    let height = metadata["size"][1]
        .as_u64()
        .context("raster height missing")? as usize;
    let count = width.checked_mul(height).context("raster size overflow")?;
    ensure!(
        width > 0 && height > 0 && count <= p.max_raster_pixels,
        "raster pixel count exceeds declared bound"
    );
    let bands = metadata["bands"]
        .as_array()
        .context("raster bands absent")?;
    ensure!(
        bands.len() == 1 && bands[0]["type"] == "Float32",
        "single Float32 terrain band required; rendered RGB is not elevation"
    );
    let band = bands[0].clone();
    ensure!(
        band.get("scale").is_none_or(|v| v.as_f64() == Some(1.0))
            && band.get("offset").is_none_or(|v| v.as_f64() == Some(0.0)),
        "raster scale/offset is not qualified"
    );
    let transform: Vec<f64> = metadata["geoTransform"]
        .as_array()
        .context("native geotransform missing")?
        .iter()
        .map(|v| v.as_f64().context("nonnumeric raster geotransform"))
        .collect::<Result<_>>()?;
    ensure!(
        transform.len() == 6
            && transform.iter().all(|v| v.is_finite())
            && transform[1] > 0.0
            && transform[5] < 0.0
            && transform[2] == 0.0
            && transform[4] == 0.0,
        "nonempty north-up grid required"
    );
    let bounds = [
        transform[0],
        transform[3] + height as f64 * transform[5],
        transform[0] + width as f64 * transform[1],
        transform[3],
    ];
    ensure!(
        bounds[0] >= 93.0 && bounds[2] <= 174.0 && bounds[1] >= -61.0 && bounds[3] <= -8.0,
        "raster lies outside qualified operation area"
    );
    let mut exported = Vec::new();
    for (name, selector) in [("raster-values.xyz", "1"), ("raster-mask.xyz", "mask,1")] {
        let target = ctx.output.join(name);
        let mut options = raster_options();
        options.extend([
            "-q".into(),
            "-of".into(),
            "XYZ".into(),
            "-b".into(),
            selector.into(),
            local.to_string_lossy().into_owned(),
            target.to_string_lossy().into_owned(),
        ]);
        run_tool(ctx.tool("gdal_translate")?, &options, None)?;
        exported.push(xyz(&target, count)?);
    }
    let nodata = band.get("noDataValue").filter(|v| !v.is_null());
    let nodata_number = nodata.and_then(|v| {
        v.as_f64()
            .or_else(|| v.as_str().and_then(|s| s.parse().ok()))
    });
    ensure!(
        nodata.is_none() || nodata_number.is_some(),
        "unrecognized native nodata encoding"
    );
    let mut cells = Vec::with_capacity(count);
    let mut valid_count = 0usize;
    let mut masked = 0usize;
    let mut nodata_count = 0usize;
    let mut zeros = 0usize;
    let mut negatives = 0usize;
    let mut minimum = f64::INFINITY;
    let mut maximum = f64::NEG_INFINITY;
    for i in 0..count {
        let v = exported[0][i];
        let m = exported[1][i];
        let row = i / width;
        let column = i % width;
        let x = transform[0] + (column as f64 + 0.5) * transform[1];
        let y = transform[3] + (row as f64 + 0.5) * transform[5];
        ensure!(
            (v[0] - x).abs() <= 1e-9 && (v[1] - y).abs() <= 1e-9 && v[..2] == m[..2],
            "native pixel/mask coordinates differ from grid"
        );
        ensure!(
            m[2] == 0.0 || m[2] == 255.0,
            "unqualified native validity mask value"
        );
        let mask_valid = m[2] != 0.0;
        let is_nodata = nodata_number.is_some_and(|n| (n.is_nan() && v[2].is_nan()) || n == v[2]);
        ensure!(
            !mask_valid || is_nodata || v[2].is_finite(),
            "unmasked nonfinite terrain cell"
        );
        let valid = mask_valid && !is_nodata && v[2].is_finite();
        if !mask_valid {
            masked += 1;
        }
        if is_nodata {
            nodata_count += 1;
        }
        if valid {
            valid_count += 1;
            minimum = minimum.min(v[2]);
            maximum = maximum.max(v[2]);
            if v[2] == 0.0 {
                zeros += 1;
            }
            if v[2] < 0.0 {
                negatives += 1;
            }
        }
        cells.push(json!({"row":row,"column":column,"x":x,"y":y,"value":v[2].is_finite().then_some(v[2]),
            "nonfinite_encoding":(!v[2].is_finite()).then(||v[2].to_string()),"mask_valid":mask_valid,"nodata":is_nodata,"valid":valid}));
    }
    let (geometry, footprint_metadata) = normalized_rectangle(ctx, "terrain-footprint", bounds)?;
    let cell_summary = json!({"width":width,"height":height,"pixel_count":count,"valid_cells":valid_count,"masked_cells":masked,
        "nodata_cells":nodata_count,"zero_valid_cells":zeros,"negative_valid_cells":negatives,
        "minimum_valid_value":(valid_count>0).then_some(minimum),"maximum_valid_value":(valid_count>0).then_some(maximum)});
    let cell_artifact = json!({"schema_version":"track05-terrain-cells-1","source_release_id":asset.receipt["source_release_id"],"asset_sha256":hash,
        "horizontal_crs":"EPSG:4326","geotransform":transform,"summary":cell_summary,"native_nodata":nodata,
        "native_mask":band.get("mask"),"cells":cells,"usage":"context_only_not_building_scale_line_of_sight"});
    fs::write(
        ctx.output.join("terrain-cells.json"),
        serde_json::to_vec(&cell_artifact)?,
    )?;
    // Replace execution-directory descriptions by producer-relative paths in
    // the persistent metadata; all scientific native fields are unchanged.
    metadata["description"] = json!(relative);
    metadata["files"] = json!([relative]);
    let mut row = ctx.row("terrain_tile", asset.receipt["source_release_id"].as_str())?;
    let unit = band["unit"].as_str().filter(|s| !s.is_empty());
    let is_public = asset.receipt["access_status"] != "synthetic";
    for (key, value) in [
        ("asset_id", json!(format!("terrain:{hash}"))),
        ("asset_uri", asset.receipt["asset_uri"].clone()),
        ("asset_sha256", json!(hash)),
        ("geometry", json!(geometry)),
        ("acquired_from", Value::Null),
        ("acquired_to", Value::Null),
        ("published_at", Value::Null),
        ("date_precision", json!("unknown")),
        ("horizontal_crs", json!("EPSG:4326")),
        ("vertical_crs", Value::Null),
        ("vertical_crs_status", json!("unknown")),
        ("height_unit", json!(unit)),
        (
            "height_unit_status",
            json!(if unit.is_some() {
                "observed"
            } else {
                "unknown"
            }),
        ),
        ("pixel_size_x", json!(transform[1])),
        ("pixel_size_y", json!(-transform[5])),
        ("pixel_size_unit", json!("degree")),
        (
            "nodata_encoding",
            json!(nodata.map(|v| {
                v.as_str()
                    .map(str::to_owned)
                    .unwrap_or_else(|| v.to_string())
            })),
        ),
        (
            "nodata_status",
            json!(if nodata.is_some() {
                "observed"
            } else {
                "unknown"
            }),
        ),
        ("raster_mask_uri", json!(format!("{relative}#mask:1"))),
        ("product_kind", json!("DEM")),
        (
            "uncertainty_metadata",
            json!({"local_asset_path":relative,"local_asset_sha256":hash,"cell_support_artifact":"terrain-cells.json",
            "native_capture_status":"unknown","native_vertical_reference":"not supplied by admitted horizontal-only TIFF",
            "native_unit_status":if unit.is_some(){"declared_in_tiff"}else{"not_declared_in_tiff"},
            "separate_product_unit_evidence":if is_public{Some("Metres in GA product documentation; not a native TIFF tag")}else{None},
            "separate_historical_vertical_evidence":if is_public{Some("Historical SRTM version 1 guide states EGM96 and no AHD correction; current TIFF tag absent")}else{None},
            "nominal_source_lineage":if is_public{Some("SRTM February 2000 with infill/processing uncertainty; not an exact modern capture interval")}else{None},
            "native_cell_summary":cell_summary,"usage":"context_only","not_a_dsm":true,"limitation":LIMITATIONS}),
        ),
    ] {
        row.insert(key.into(), value);
    }
    contracts::validate_row("terrain_tile", &json!(row))?;
    ctx.write_table("terrain_tile", vec![json!(row)])?;
    Ok((
        json!({"metadata":metadata,"cell_summary":cell_summary,"asset_local_path":relative,"asset_sha256":hash}),
        footprint_metadata,
    ))
}

pub fn run(ctx: &mut Context) -> Result<Value> {
    let p: Parameters = serde_json::from_value(ctx.job.parameters.clone())?;
    ensure!(p.adapter == ADAPTER, "unqualified indoor import adapter");
    ensure!(
        ctx.job.assets.len() == 2 && ctx.job.dependencies.is_empty(),
        "indoor import needs exactly building and terrain assets, without unrelated dependencies"
    );
    ensure!(
        (1..=100_000).contains(&p.max_source_records)
            && p.source_record_count <= p.max_source_records
            && (1..=20_000).contains(&p.max_selected_records)
            && (1..=67_108_864).contains(&p.max_uncompressed_bytes)
            && (1..=100_000).contains(&p.max_raster_pixels),
        "bounded source/raster resource limits required"
    );
    let bbox = p.building_selection.bbox_xy;
    ensure!(
        bbox.iter().all(|v| v.is_finite())
            && bbox[0] < bbox[2]
            && bbox[1] < bbox[3]
            && bbox[0] >= 93.0
            && bbox[2] <= 174.0
            && bbox[1] >= -61.0
            && bbox[3] <= -8.0,
        "nonempty declared source selection rectangle required"
    );
    ensure!(
        p.building_selection.bbox_crs == "EPSG:4326"
            && p.building_selection.method == "whole_geometry_envelope_intersects",
        "unqualified source selection rule or CRS"
    );
    ensure!(
        p.coordinate_operation == "+proj=noop"
            && p.operation_accuracy_m == 3.0
            && !p.operation_ballpark
            && p.operation_evidence == "urn:dhe:qualified-proj:INVERSE(EPSG):8450",
        "qualified inverse EPSG8450 and stated 3 metre accuracy required"
    );
    let building = ctx.asset("buildings_original")?.clone();
    let terrain = ctx.asset("terrain_original")?.clone();
    receipt(&building.receipt, "buildings")?;
    receipt(&terrain.receipt, "terrain")?;
    ensure!(
        (building.receipt["access_status"] == "synthetic")
            == (terrain.receipt["access_status"] == "synthetic"),
        "synthetic and empirical source admission must remain separate"
    );
    if building.receipt["access_status"] != "synthetic" {
        ensure!(
            p.source_record_count == 68_245 && bbox == [145.7, -16.93, 145.75, -16.87],
            "first public adapter is bounded to its qualified original source and selection"
        );
    }
    fs::create_dir(ctx.output.join("artifacts"))?;
    fs::create_dir(ctx.output.join("rasters"))?;
    let native = ctx.output.join("native-original.geojson");
    let (records, bytes, candidate_count) = stream_source(ctx, &p, &building.path, &native)?;
    let selected = if candidate_count == 0 {
        BTreeMap::new()
    } else {
        native_metadata(ctx, &native, 4326)?;
        let counts = ctx.query(&format!(
            "SELECT count(*) AS n FROM ST_Read({});",
            sql_literal(&native.to_string_lossy())
        ))?;
        ensure!(
            counts[0]["n"] == candidate_count,
            "native reader changed original candidate count"
        );
        native_rows(ctx, &native, Some(bbox))?
    };
    let parent_sha = building.receipt["sha256"].as_str().unwrap();
    let derivative = verify_selection(ctx, &p, &records, &selected, parent_sha)?;
    let target = ctx.output.join("canonical-buildings.gpkg");
    let mut converted = BTreeMap::new();
    let mut building_operation = Value::Null;
    if !selected.is_empty() {
        let path = ctx.output.join("native-selected.geojson");
        let features:Vec<Value>=selected.keys().map(|&i|json!({"type":"Feature","properties":{"line_id":i},"geometry":records[i-1].selected_geometry})).collect();
        fs::write(
            &path,
            serde_json::to_vec(&json!({"type":"FeatureCollection","features":features}))?,
        )?;
        building_operation = transform(ctx, &path, &target)?;
        converted = native_rows(ctx, &target, None)?;
        ensure!(
            selected.keys().eq(converted.keys()),
            "native conversion changed selected source grain"
        );
        for (id, before) in &selected {
            ensure!(
                before["points"] == converted[id]["points"],
                "native conversion changed source vertex count"
            );
            if valid(before) {
                ensure!(
                    valid(&converted[id]),
                    "coordinate operation invalidated source geometry"
                );
            }
        }
    }
    let source_id = building.receipt["source_release_id"].as_str().unwrap();
    let mut rows = Vec::new();
    let mut decisions = Vec::with_capacity(records.len());
    let mut excluded = 0;
    let mut unknown_location = 0;
    let mut height_unknown = 0;
    for r in &records {
        let (decision, reason) = if r.raw_geometry_status != "native_candidate" {
            unknown_location += 1;
            ("excluded", r.raw_geometry_status)
        } else if let Some(native) = selected.get(&r.index) {
            if valid(native) {
                ("admitted", "valid_selected_geometry")
            } else {
                excluded += 1;
                ("excluded", "invalid_geometry")
            }
        } else {
            ("outside_selection", "native_envelope_disjoint")
        };
        if decision == "admitted" {
            let height = optional_measure(&r.properties, "height")?;
            let confidence = optional_measure(&r.properties, "confidence")?;
            if height.is_none() {
                height_unknown += 1;
            }
            let mut row = ctx.row("building", Some(source_id))?;
            for (key, value) in [
                ("source_building_id", json!(r.index.to_string())),
                ("geometry", converted[&r.index]["geometry"].clone()),
                ("acquired_from", Value::Null),
                ("acquired_to", Value::Null),
                ("date_precision", json!("unknown")),
                ("height_m", json!(height)),
                (
                    "height_m_status",
                    json!(if height.is_some() {
                        "estimated"
                    } else {
                        "unknown"
                    }),
                ),
                (
                    "height_reference",
                    json!(height.map(|_| "model-estimated mean above_ground height in metres")),
                ),
                ("source_confidence", json!(confidence)),
                (
                    "source_confidence_status",
                    json!(if confidence.is_some() {
                        "estimated"
                    } else {
                        "unknown"
                    }),
                ),
                (
                    "confidence_scale",
                    json!(confidence.map(
                        |_| "0–1 model footprint-detection confidence; not height uncertainty"
                    )),
                ),
                ("residential_probability", Value::Null),
                ("residential_probability_status", json!("unknown")),
                ("material_class", Value::Null),
                ("material_status", json!("unknown")),
                ("material_evidence", json!("unknown")),
                ("material_evidence_uri", Value::Null),
                ("duplicate_group_id", Value::Null),
                (
                    "raw_id_mapping",
                    json!({"source_asset_sha256":parent_sha,"source_record_sha256":r.hash,
                    "source_record_id":null,"source_record_index":r.index,"raw_properties":r.properties}),
                ),
            ] {
                row.insert(key.into(), value);
            }
            rows.push(json!(row));
        }
        decisions.push(json!({"source_record_index":r.index,"source_record_sha256":r.hash,"raw_properties":r.properties,
            "source_geometry_status":r.raw_geometry_status,"selected":selected.contains_key(&r.index),"decision":decision,"reason":reason}));
    }
    let mut groups = BTreeMap::<String, Vec<usize>>::new();
    for (i, row) in rows.iter().enumerate() {
        groups
            .entry(row["geometry"].as_str().unwrap().into())
            .or_default()
            .push(i);
    }
    let mut duplicate_groups = Vec::new();
    for (geometry, indices) in groups.iter().filter(|(_, v)| v.len() > 1) {
        let hash = sha256_bytes(&hex::decode(geometry)?);
        let id = format!("encoded-footprint:{source_id}:{hash}");
        for &i in indices {
            rows[i]["duplicate_group_id"] = json!(id);
        }
        duplicate_groups.push(json!({"duplicate_group_id":id,"source_building_ids":indices.iter().map(|&i|rows[i]["source_building_id"].clone()).collect::<Vec<_>>(),"basis":"identical canonical WKB only; not independent physical buildings"}));
    }
    let admitted = rows.len();
    ctx.write_table("building", rows)?;
    let (domain_geometry, domain_metadata) = normalized_rectangle(ctx, "selection-domain", bbox)?;
    let domain = json!({"schema_version":"track05-selection-domain-1","native_crs":"EPSG:4326","canonical_crs":"EPSG:7844",
        "bbox_xy":bbox,"method":"whole_geometry_envelope_intersects","source_release_id":source_id,"source_asset_sha256":parent_sha,
        "geometry":domain_geometry,"geometry_sha256":sha256_bytes(&hex::decode(&domain_geometry)?),
        "source_complete_for_declared_selection":unknown_location==0 && excluded==0,"unknown_location_records":unknown_location,
        "meaning":"complete pinned-source selection only; no physical-building census, population coverage or occupancy claim"});
    fs::write(
        ctx.output.join("selection-domain.json"),
        serde_json::to_vec_pretty(&domain)?,
    )?;
    let (raster, raster_footprint_operation) = import_raster(ctx, &p)?;
    let operation = json!({"source_crs":"EPSG:4326","target_crs":"EPSG:7844","operation_id":"INVERSE(EPSG):8450; native GDAL explicit +proj=noop",
        "accuracy_m":3.0,"accuracy_m_status":"estimated","grid_files":[],"axis_order":"xy"});
    ctx.job.parameters["crs_operations"] = json!([operation]);
    fs::write(
        ctx.output.join("native-operation.json"),
        serde_json::to_vec_pretty(&json!({"operation":operation,"source_epoch":"unknown",
        "source_positional_accuracy":"unknown","building_operation_executed":!selected.is_empty(),"building_target_metadata":building_operation,
        "selection_domain_target_metadata":domain_metadata,"terrain_footprint_target_metadata":raster_footprint_operation,
        "network_access":"denied_by_inherited_offline_guard","native_vector_repair":"none","raster_resampling":"none"}))?,
    )?;
    let counts = json!({"original_records":records.len(),"native_candidates":candidate_count,"selected_records":selected.len(),
        "admitted_buildings":admitted,"excluded_selected_geometry":excluded,"unknown_location_records":unknown_location,
        "outside_selection_records":candidate_count-selected.len(),"admitted_unknown_heights":height_unknown,"exact_duplicate_groups":duplicate_groups.len()});
    fs::write(
        ctx.output.join("admission.json"),
        serde_json::to_vec(
            &json!({"schema_version":"track05-import-admission-1","adapter":ADAPTER,
        "source_hashes":[{"source_release_id":source_id,"sha256":parent_sha,"terms_sha256":building.receipt["terms_sha256"]},
            {"source_release_id":terrain.receipt["source_release_id"],"sha256":terrain.receipt["sha256"],"terms_sha256":terrain.receipt["terms_sha256"]}],
        "counts":counts,"uncompressed_source_bytes":bytes,"derivative_verification":derivative,"decisions":decisions,"duplicate_groups":duplicate_groups,
        "selection_domain_sha256":sha256_file(&ctx.output.join("selection-domain.json"))?,"terrain":raster,"limitations":LIMITATIONS}),
        )?,
    )?;
    Ok(
        json!({"adapter":ADAPTER,"counts":counts,"terrain":raster["cell_summary"],"scope":"bounded_source_import_only","calibrated_scores_created":0,"limitations":LIMITATIONS}),
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn legacy_missing_is_not_a_negative_measure() {
        assert_eq!(
            optional_measure(&json!({"height":-1}), "height").unwrap(),
            None
        );
        assert_eq!(
            optional_measure(&json!({"height":null}), "height").unwrap(),
            None
        );
        assert_eq!(
            optional_measure(&json!({"height":0}), "height").unwrap(),
            Some(0.0)
        );
        assert!(optional_measure(&json!({"height":-2}), "height").is_err());
        assert!(optional_measure(&json!({"confidence":1.1}), "confidence").is_err());
    }
    #[test]
    fn native_candidate_preserves_raw_dimension_and_ring_guards() {
        assert_eq!(
            raw_geometry(&rectangle([145.7, -16.9, 145.71, -16.89]))
                .unwrap()
                .0,
            "native_candidate"
        );
        let mut g = rectangle([145.7, -16.9, 145.71, -16.89]);
        g["coordinates"][0][1] = json!([145.71, -16.9, 3]);
        assert_eq!(raw_geometry(&g).unwrap().0, "unsupported_dimensions");
        g = rectangle([145.7, -16.9, 145.71, -16.89]);
        g["coordinates"][0][4] = json!([145.72, -16.9]);
        assert_eq!(raw_geometry(&g).unwrap().0, "invalid_geometry_encoding");
        assert_eq!(raw_geometry(&Value::Null).unwrap().0, "missing_geometry");
    }
    #[test]
    fn publisher_source_terms_and_capture_cannot_be_substituted() {
        let original = contracts::parse_json(MS_RECEIPT).unwrap();
        receipt(&original, "buildings").unwrap();
        for key in ["licence_name", "source_crs", "reference_period"] {
            let mut changed = original.clone();
            changed[key] = json!("changed");
            assert!(receipt(&changed, "buildings").is_err());
        }
        let mut changed = original;
        changed["access_status"] = json!("synthetic");
        assert!(receipt(&changed, "buildings").is_err());
    }
}

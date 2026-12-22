// SPDX-License-Identifier: Apache-2.0
// Zero-server offline Australian Digital Health Equity Atlas core module.
// Runs identically in browser ES modules and Node.js (zero network calls).

export const ATLAS_SCHEMA_VERSION = "0.1";
export const COUNTRY_CODE = "AU";
export const MAX_BUNDLE_BYTES = 10_000_000;
export const PMTILES_HEADER_BYTES = 127;

export const ALLOWED_EPISTEMIC_CLASSES = Object.freeze([
  "observed",
  "derived_descriptive",
  "modelled_scenario",
  "partial_id_bound",
  "suppressed",
  "unknown",
]);

export const ALLOWED_VALUE_STATUSES = Object.freeze([
  "observed",
  "suppressed",
  "unknown",
  "low_support",
]);

export const ALLOWED_LICENCES = Object.freeze([
  "CC BY 4.0",
  "CC BY-NC-SA 4.0",
]);

export const AUSTRALIAN_STATES = Object.freeze([
  "NSW",
  "VIC",
  "QLD",
  "SA",
  "WA",
  "TAS",
  "NT",
  "ACT",
]);

export const CARE_GEOGRAPHY_TYPES = Object.freeze(["ILOC", "IARE"]);

export const ACCESSIBLE_PALETTE = Object.freeze({
  pageBg: "#f2f6f5",
  cardBg: "#ffffff",
  textPrimary: "#183036",
  textSecondary: "#2d4a50",
  accentBg: "#005c50",
  accentText: "#ffffff",
  linkText: "#005450",
  passBg: "#d1fae5",
  passText: "#064e3b",
  holdBg: "#fef3c7",
  holdText: "#7c2d12",
  focusRing: "#b54b02",
});

const SA3_CODE_RE = /^[1-9]\d{4}$/;
const HEX_COLOR_RE = /^#[0-9a-fA-F]{6}$/;

const PMTILES_TILE_TYPES = Object.freeze({
  0: "unknown",
  1: "mvt",
  2: "png",
  3: "jpeg",
  4: "webp",
  5: "avif",
});

const PMTILES_COMPRESSIONS = Object.freeze({
  0: "unknown",
  1: "none",
  2: "gzip",
  3: "brotli",
  4: "zstd",
});

function baseHolds() {
  return {
    track_11_causal_status: "not_estimable",
    track_11_economic_status: "not_estimable",
    empirical_design_accepted: false,
    economic_model_accepted: false,
    causal_effect: null,
    qaly_gain: null,
    icer: null,
    platinum_storage_tier_in_rust: false,
    analytical_admission: false,
    emails_sent: 0,
  };
}

function requireCond(condition, message) {
  if (!condition) {
    throw new Error(message);
  }
}

function isFiniteNumber(value) {
  return typeof value === "number" && Number.isFinite(value);
}

function escapeXml(text) {
  return String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function channelToLinear(hexPair) {
  const c = parseInt(hexPair, 16) / 255;
  return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
}

export function relativeLuminance(hexColor) {
  requireCond(
    typeof hexColor === "string" && HEX_COLOR_RE.test(hexColor),
    `invalid hex color: ${String(hexColor)}`,
  );
  const r = channelToLinear(hexColor.slice(1, 3));
  const g = channelToLinear(hexColor.slice(3, 5));
  const b = channelToLinear(hexColor.slice(5, 7));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrastRatio(hexA, hexB) {
  const lumA = relativeLuminance(hexA);
  const lumB = relativeLuminance(hexB);
  const hi = Math.max(lumA, lumB);
  const lo = Math.min(lumA, lumB);
  return Math.round(((hi + 0.05) / (lo + 0.05)) * 100) / 100;
}

export function validateCareReceipt(receipt) {
  if (!receipt || typeof receipt !== "object" || Array.isArray(receipt)) {
    return false;
  }
  return (
    typeof receipt.receipt_id === "string" &&
    receipt.receipt_id.trim().length > 0 &&
    typeof receipt.signed_by === "string" &&
    receipt.signed_by.trim().length > 0
  );
}

async function sha256Hex(bytes) {
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest), (n) =>
    n.toString(16).padStart(2, "0"),
  ).join("");
}

function readUint64LE(view, offset) {
  const lo = view.getUint32(offset, true);
  const hi = view.getUint32(offset + 4, true);
  const val = hi * 4294967296 + lo;
  requireCond(Number.isSafeInteger(val), "PMTiles 64-bit integer exceeds safe range.");
  return val;
}

export async function inspectPmTilesHeader(bytes) {
  requireCond(
    bytes instanceof Uint8Array && bytes.length >= PMTILES_HEADER_BYTES,
    `PMTiles archive header must be at least ${PMTILES_HEADER_BYTES} bytes.`,
  );
  const magic = new TextDecoder("ascii").decode(bytes.subarray(0, 7));
  requireCond(magic === "PMTiles", "Invalid PMTiles magic bytes.");
  const specVersion = bytes[7];
  requireCond(specVersion === 3, `Unsupported PMTiles version: ${specVersion}.`);

  const headerSlice = bytes.subarray(0, PMTILES_HEADER_BYTES);
  const view = new DataView(
    headerSlice.buffer,
    headerSlice.byteOffset,
    headerSlice.byteLength,
  );

  const rootDirOffset = readUint64LE(view, 8);
  const rootDirBytes = readUint64LE(view, 16);
  const jsonMetaOffset = readUint64LE(view, 24);
  const jsonMetaBytes = readUint64LE(view, 32);
  const tileDataOffset = readUint64LE(view, 56);
  const tileDataBytes = readUint64LE(view, 64);
  const addressedTiles = readUint64LE(view, 72);
  const tileEntries = readUint64LE(view, 80);
  const tileContents = readUint64LE(view, 88);

  requireCond(
    rootDirOffset >= PMTILES_HEADER_BYTES && rootDirBytes > 0,
    "Invalid PMTiles root directory bounds.",
  );

  const clusteredByte = bytes[96];
  requireCond(
    clusteredByte === 0 || clusteredByte === 1,
    `Invalid PMTiles clustered flag: ${clusteredByte}.`,
  );
  const clustered = clusteredByte === 1;
  const internalCompression = PMTILES_COMPRESSIONS[bytes[97]];
  const tileCompression = PMTILES_COMPRESSIONS[bytes[98]];
  const tileType = PMTILES_TILE_TYPES[bytes[99]];
  requireCond(internalCompression !== undefined, "Unknown internal compression.");
  requireCond(tileCompression !== undefined, "Unknown tile compression.");
  requireCond(tileType !== undefined, "Unknown PMTiles tile type.");

  const minZoom = bytes[100];
  const maxZoom = bytes[101];
  requireCond(
    minZoom <= maxZoom && maxZoom <= 24,
    `Invalid PMTiles zoom range: ${minZoom}..${maxZoom}.`,
  );

  const minLon = Math.round((view.getInt32(102, true) / 1e7) * 1e6) / 1e6;
  const minLat = Math.round((view.getInt32(106, true) / 1e7) * 1e6) / 1e6;
  const maxLon = Math.round((view.getInt32(110, true) / 1e7) * 1e6) / 1e6;
  const maxLat = Math.round((view.getInt32(114, true) / 1e7) * 1e6) / 1e6;
  const centerZoom = bytes[118];
  const centerLon = Math.round((view.getInt32(119, true) / 1e7) * 1e6) / 1e6;
  const centerLat = Math.round((view.getInt32(123, true) / 1e7) * 1e6) / 1e6;

  requireCond(
    minZoom <= centerZoom && centerZoom <= maxZoom,
    `Invalid PMTiles center zoom ${centerZoom} outside ${minZoom}..${maxZoom}.`,
  );
  requireCond(
    minLon < maxLon && minLat < maxLat,
    "Invalid PMTiles bounding box ordering.",
  );
  requireCond(
    minLon <= centerLon &&
      centerLon <= maxLon &&
      minLat <= centerLat &&
      centerLat <= maxLat,
    "PMTiles center coordinates fall outside bounding box.",
  );
  const australiaBoundsOk =
    minLon >= 110.0 &&
    maxLon <= 160.0 &&
    minLat >= -46.0 &&
    maxLat <= -8.0;
  requireCond(
    australiaBoundsOk,
    "PMTiles bounding box falls outside the Australia-only envelope.",
  );

  const headerSha256 = await sha256Hex(headerSlice);
  return {
    schema_version: ATLAS_SCHEMA_VERSION,
    format: "PMTiles",
    spec_version: specVersion,
    country_code: COUNTRY_CODE,
    header_sha256: headerSha256,
    inspected_bytes: bytes.length,
    root_dir_offset: rootDirOffset,
    root_dir_bytes: rootDirBytes,
    json_metadata_offset: jsonMetaOffset,
    json_metadata_bytes: jsonMetaBytes,
    tile_data_offset: tileDataOffset,
    tile_data_bytes: tileDataBytes,
    addressed_tiles_count: addressedTiles,
    tile_entries_count: tileEntries,
    tile_contents_count: tileContents,
    clustered,
    internal_compression: internalCompression,
    tile_compression: tileCompression,
    tile_type: tileType,
    min_zoom: minZoom,
    max_zoom: maxZoom,
    bbox: [minLon, minLat, maxLon, maxLat],
    center: [centerLon, centerLat, centerZoom],
    australia_bounds_ok: australiaBoundsOk,
    ...baseHolds(),
  };
}

export function evaluatePlatinumChecklist(
  bundle,
  { careGovernanceReceipt = null } = {},
) {
  requireCond(
    bundle && typeof bundle === "object" && !Array.isArray(bundle),
    "Atlas bundle must be a JSON object.",
  );
  requireCond(
    bundle.country_code === COUNTRY_CODE,
    `Only Australia (AU) bundles are permitted; got ${String(bundle.country_code)}.`,
  );
  requireCond(
    Array.isArray(bundle.records) && bundle.records.length > 0,
    "Atlas bundle must include a non-empty records array.",
  );

  const seenSa3 = new Set();
  const licenceCounts = { "CC BY 4.0": 0, "CC BY-NC-SA 4.0": 0 };
  const statusCounts = {
    observed: 0,
    suppressed: 0,
    unknown: 0,
    low_support: 0,
  };
  const epistemicCounts = {};
  const suppressedByState = {};
  const stateHasPublishedTotal = new Set(
    Array.isArray(bundle.published_state_totals)
      ? bundle.published_state_totals
      : [],
  );

  let careRowsCount = 0;
  let allLicencesValid = true;
  let allEpistemicValid = true;
  let suppressionZeroCoerced = false;

  for (const row of bundle.records) {
    requireCond(
      row && typeof row === "object" && !Array.isArray(row),
      "Each SA3 record must be an object.",
    );
    const sa3 = row.sa3_code;
    requireCond(
      typeof sa3 === "string" && SA3_CODE_RE.test(sa3),
      `Invalid Australian 5-digit SA3 code: ${String(sa3)}.`,
    );
    requireCond(!seenSa3.has(sa3), `Duplicate sa3_code in bundle: ${sa3}.`);
    seenSa3.add(sa3);

    const state = row.state;
    requireCond(
      typeof state === "string" && AUSTRALIAN_STATES.includes(state),
      `Invalid Australian state/territory code: ${String(state)}.`,
    );

    const vstatus = row.value_status;
    requireCond(
      typeof vstatus === "string" && ALLOWED_VALUE_STATUSES.includes(vstatus),
      `Invalid value_status for ${sa3}: ${String(vstatus)}.`,
    );
    statusCounts[vstatus] += 1;

    const hd = row.health_deficit;
    const dg = row.digital_gap;
    if (vstatus === "observed" || vstatus === "low_support") {
      requireCond(
        isFiniteNumber(hd) && hd >= 0 && hd <= 1,
        `health_deficit must lie in [0, 1] for ${sa3}.`,
      );
      requireCond(
        isFiniteNumber(dg) && dg >= 0 && dg <= 1,
        `digital_gap must lie in [0, 1] for ${sa3}.`,
      );
    } else {
      if (hd !== null || dg !== null) {
        suppressionZeroCoerced = true;
        throw new Error(
          `Suppressed/unknown SA3 ${sa3} must keep null values (never zero-coerced).`,
        );
      }
      if (vstatus === "suppressed") {
        suppressedByState[state] = (suppressedByState[state] || 0) + 1;
      }
    }

    const eclass = row.epistemic_class;
    if (eclass === "causal_estimate") {
      throw new Error(
        "causal_estimate is refused while TRACK-11 remains not_estimable.",
      );
    }
    if (
      typeof eclass !== "string" ||
      !ALLOWED_EPISTEMIC_CLASSES.includes(eclass)
    ) {
      allEpistemicValid = false;
      throw new Error(`Unsupported epistemic_class for ${sa3}: ${String(eclass)}.`);
    }
    epistemicCounts[eclass] = (epistemicCounts[eclass] || 0) + 1;

    const licence = row.licence;
    if (typeof licence !== "string" || !ALLOWED_LICENCES.includes(licence)) {
      allLicencesValid = false;
      throw new Error(`Unsupported licence for ${sa3}: ${String(licence)}.`);
    }
    licenceCounts[licence] += 1;

    const geoType = row.geography_type || "SA3";
    if (CARE_GEOGRAPHY_TYPES.includes(geoType)) {
      careRowsCount += 1;
    }
  }

  // Secondary suppression non-reconstructability check:
  // If a state total is published and exactly one SA3 in that state is
  // suppressed, the suppressed cell could be reconstructed by subtraction.
  const reconstructableStates = Object.entries(suppressedByState)
    .filter(([st, cnt]) => cnt === 1 && stateHasPublishedTotal.has(st))
    .map(([st]) => st)
    .sort();

  const licenceSeparated =
    bundle.licence_separation_enforced === true &&
    !(
      licenceCounts["CC BY-NC-SA 4.0"] > 0 &&
      bundle.declared_bundle_licence === "CC BY 4.0"
    );

  const effectiveReceipt =
    careGovernanceReceipt || bundle.care_governance_receipt || null;
  const careReceiptValid = validateCareReceipt(effectiveReceipt);
  const careHold = careRowsCount > 0 && !careReceiptValid;

  const gate1 = {
    gate: "licence_separation",
    passed: allLicencesValid && licenceSeparated,
    detail:
      licenceCounts["CC BY-NC-SA 4.0"] > 0
        ? "CC BY 4.0 and CC BY-NC-SA 4.0 strata separated."
        : "Single-licence CC BY 4.0 bundle verified.",
  };
  const gate2 = {
    gate: "non_reconstructable_suppression",
    passed: !suppressionZeroCoerced && reconstructableStates.length === 0,
    reconstructable_states: reconstructableStates,
    detail:
      reconstructableStates.length === 0
        ? "No zero-coerced or single-cell reconstructable suppressions."
        : `Reconstructable single-cell suppression in: ${reconstructableStates.join(", ")}.`,
  };
  const gate3 = {
    gate: "epistemic_badge",
    passed:
      allEpistemicValid && typeof bundle.synthetic_demonstration === "boolean",
    detail: bundle.synthetic_demonstration
      ? "Epistemic classes verified; synthetic_demonstration=true stamped."
      : "Epistemic classes verified; TRACK-11 holds preserved.",
  };
  const gate4 = {
    gate: "care_governance_receipt",
    passed: !careHold,
    first_nations_strata_present: careRowsCount > 0,
    care_rows_count: careRowsCount,
    care_governance_receipt_supplied: careReceiptValid,
    public_promotion_hold: careHold,
    detail: careHold
      ? "CARE hold active: ILOC/IARE strata require a signed governance receipt before public promotion."
      : careRowsCount > 0
        ? "CARE governance receipt supplied for ILOC/IARE strata."
        : "No ILOC/IARE First Nations strata in bundle.",
  };

  const gates = [gate1, gate2, gate3, gate4];
  const platinumReady = gates.every((g) => g.passed);

  return {
    schema_version: ATLAS_SCHEMA_VERSION,
    country_code: COUNTRY_CODE,
    conceptual_boundary_only: true,
    platinum_ready: platinumReady,
    gates,
    record_count: bundle.records.length,
    licence_counts: licenceCounts,
    value_status_counts: statusCounts,
    epistemic_class_counts: Object.fromEntries(
      Object.entries(epistemicCounts).sort(([a], [b]) => a.localeCompare(b)),
    ),
    suppressed_coerced_to_zero: false,
    synthetic_demonstration: bundle.synthetic_demonstration === true,
    ...baseHolds(),
  };
}

export async function inspectAtlasBundle(
  bytes,
  { careGovernanceReceipt = null } = {},
) {
  requireCond(
    bytes instanceof Uint8Array &&
      bytes.length > 0 &&
      bytes.length <= MAX_BUNDLE_BYTES,
    `Atlas JSON bundle must be between 1 and ${MAX_BUNDLE_BYTES} bytes.`,
  );
  const sha256 = await sha256Hex(bytes);
  const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  const bundle = JSON.parse(text);
  const checklist = evaluatePlatinumChecklist(bundle, {
    careGovernanceReceipt,
  });

  const ccBy4 = bundle.records.filter((r) => r.licence === "CC BY 4.0");
  const ccByNcSa4 = bundle.records.filter((r) => r.licence === "CC BY-NC-SA 4.0");

  return {
    sha256,
    bytes: bytes.length,
    bundle_id: String(bundle.bundle_id || "unnamed-offline-bundle"),
    data_origin: String(bundle.data_origin || "user_supplied_offline_bundle"),
    licence_partitions: {
      "CC BY 4.0": ccBy4.length,
      "CC BY-NC-SA 4.0": ccByNcSa4.length,
    },
    platinum_checklist: checklist,
  };
}

export function buildSyntheticAustralianDemoBundle() {
  return {
    schema_version: ATLAS_SCHEMA_VERSION,
    bundle_id: "au-sa3-synthetic-atlas-demo-v1",
    country_code: COUNTRY_CODE,
    synthetic_demonstration: true,
    data_origin: "synthetic_benchmark_not_empirical_au_data",
    licence_separation_enforced: true,
    declared_bundle_licence: "separated_by_record",
    published_state_totals: ["NSW", "VIC", "QLD", "SA", "WA", "TAS", "NT", "ACT"],
    records: [
      {
        sa3_code: "10102",
        sa3_name: "Queanbeyan (Synthetic)",
        state: "NSW",
        geography_type: "SA3",
        value_status: "observed",
        epistemic_class: "derived_descriptive",
        health_deficit: 0.34,
        digital_gap: 0.28,
        licence: "CC BY 4.0",
        source_family: "ABS_AIHW_PUBLIC",
      },
      {
        sa3_code: "10501",
        sa3_name: "Bourke - Cobar - Coonamble (Synthetic)",
        state: "NSW",
        geography_type: "SA3",
        value_status: "low_support",
        epistemic_class: "modelled_scenario",
        health_deficit: 0.81,
        digital_gap: 0.76,
        licence: "CC BY-NC-SA 4.0",
        source_family: "PHIDU_ADII_SCENARIO",
      },
      {
        sa3_code: "20101",
        sa3_name: "Ballarat (Synthetic)",
        state: "VIC",
        geography_type: "SA3",
        value_status: "observed",
        epistemic_class: "derived_descriptive",
        health_deficit: 0.41,
        digital_gap: 0.33,
        licence: "CC BY 4.0",
        source_family: "ABS_AIHW_PUBLIC",
      },
      {
        sa3_code: "21501",
        sa3_name: "Grampians (Synthetic)",
        state: "VIC",
        geography_type: "SA3",
        value_status: "unknown",
        epistemic_class: "unknown",
        health_deficit: null,
        digital_gap: null,
        licence: "CC BY 4.0",
        source_family: "ABS_AIHW_PUBLIC",
      },
      {
        sa3_code: "30601",
        sa3_name: "Cairns - North (Synthetic)",
        state: "QLD",
        geography_type: "SA3",
        value_status: "observed",
        epistemic_class: "derived_descriptive",
        health_deficit: 0.56,
        digital_gap: 0.49,
        licence: "CC BY 4.0",
        source_family: "ABS_AIHW_PUBLIC",
      },
      {
        sa3_code: "31501",
        sa3_name: "Far North (Synthetic CARE Demo)",
        state: "QLD",
        geography_type: "ILOC",
        value_status: "suppressed",
        epistemic_class: "suppressed",
        health_deficit: null,
        digital_gap: null,
        licence: "CC BY-NC-SA 4.0",
        source_family: "TARGET_17_CARE_DEMO",
      },
      {
        sa3_code: "31502",
        sa3_name: "Outback - North (Synthetic)",
        state: "QLD",
        geography_type: "SA3",
        value_status: "suppressed",
        epistemic_class: "suppressed",
        health_deficit: null,
        digital_gap: null,
        licence: "CC BY 4.0",
        source_family: "ABS_AIHW_PUBLIC",
      },
      {
        sa3_code: "40601",
        sa3_name: "Eyre Peninsula and South West (Synthetic)",
        state: "SA",
        geography_type: "SA3",
        value_status: "observed",
        epistemic_class: "modelled_scenario",
        health_deficit: 0.62,
        digital_gap: 0.58,
        licence: "CC BY-NC-SA 4.0",
        source_family: "PHIDU_ADII_SCENARIO",
      },
      {
        sa3_code: "51001",
        sa3_name: "Kimberley (Synthetic)",
        state: "WA",
        geography_type: "SA3",
        value_status: "low_support",
        epistemic_class: "partial_id_bound",
        health_deficit: 0.79,
        digital_gap: 0.82,
        licence: "CC BY 4.0",
        source_family: "ABS_AIHW_PUBLIC",
      },
      {
        sa3_code: "60403",
        sa3_name: "West Coast (Synthetic)",
        state: "TAS",
        geography_type: "SA3",
        value_status: "observed",
        epistemic_class: "derived_descriptive",
        health_deficit: 0.67,
        digital_gap: 0.55,
        licence: "CC BY 4.0",
        source_family: "ABS_AIHW_PUBLIC",
      },
      {
        sa3_code: "70201",
        sa3_name: "Alice Springs (Synthetic)",
        state: "NT",
        geography_type: "SA3",
        value_status: "observed",
        epistemic_class: "derived_descriptive",
        health_deficit: 0.74,
        digital_gap: 0.69,
        licence: "CC BY 4.0",
        source_family: "ABS_AIHW_PUBLIC",
      },
      {
        sa3_code: "80105",
        sa3_name: "North Canberra (Synthetic)",
        state: "ACT",
        geography_type: "SA3",
        value_status: "observed",
        epistemic_class: "derived_descriptive",
        health_deficit: 0.18,
        digital_gap: 0.14,
        licence: "CC BY 4.0",
        source_family: "ABS_AIHW_PUBLIC",
      },
    ],
  };
}

function tileFill(record) {
  if (record.value_status === "suppressed") return "url(#hatch-suppressed)";
  if (record.value_status === "unknown") return "url(#hatch-unknown)";
  if (record.value_status === "low_support") return "url(#hatch-low-support)";
  const joint = 0.5 * (record.health_deficit + record.digital_gap);
  if (joint >= 0.65) return "#7c2d12";
  if (joint >= 0.45) return "#0f766e";
  return "#1d4ed8";
}

function tileTextColor(record) {
  if (
    record.value_status === "suppressed" ||
    record.value_status === "unknown" ||
    record.value_status === "low_support"
  ) {
    return "#183036";
  }
  return "#ffffff";
}

export function renderAtlasSvg(
  records,
  { stateFilter = "ALL", licenceFilter = "ALL", synthetic = true } = {},
) {
  const filtered = records.filter((r) => {
    if (stateFilter !== "ALL" && r.state !== stateFilter) return false;
    if (licenceFilter !== "ALL" && r.licence !== licenceFilter) return false;
    return true;
  });

  const cols = 4;
  const tileW = 178;
  const tileH = 74;
  const gap = 10;
  const padX = 16;
  const headerH = 52;
  const rows = Math.max(1, Math.ceil(filtered.length / cols));
  const width = padX * 2 + cols * tileW + (cols - 1) * gap;
  const height = headerH + rows * (tileH + gap) + 38;

  const banner = synthetic
    ? "SYNTHETIC DEMONSTRATION (NOT EMPIRICAL AU DATA) — TRACK-11 HOLDS ACTIVE"
    : "OFFLINE LOCAL BUNDLE — TRACK-11 EMPIRICAL HOLDS ACTIVE";

  const tiles = filtered
    .map((rec, idx) => {
      const col = idx % cols;
      const row = Math.floor(idx / cols);
      const x = padX + col * (tileW + gap);
      const y = headerH + row * (tileH + gap);
      const fill = tileFill(rec);
      const fg = tileTextColor(rec);
      const metricLine =
        rec.health_deficit === null
          ? `${rec.value_status.toUpperCase()} (null)`
          : `HD ${rec.health_deficit.toFixed(2)} · DG ${rec.digital_gap.toFixed(2)}`;
      const careTag = CARE_GEOGRAPHY_TYPES.includes(rec.geography_type)
        ? " · CARE HOLD"
        : "";
      return [
        `<g role="listitem" aria-label="${escapeXml(rec.sa3_code)} ${escapeXml(rec.state)} ${escapeXml(rec.value_status)}">`,
        `<rect x="${x}" y="${y}" width="${tileW}" height="${tileH}" rx="6" fill="${fill}" stroke="#183036" stroke-width="1.2"/>`,
        `<text x="${x + 8}" y="${y + 18}" fill="${fg}" font-size="11" font-weight="700">${escapeXml(rec.sa3_code)} · ${escapeXml(rec.state)}${escapeXml(careTag)}</text>`,
        `<text x="${x + 8}" y="${y + 35}" fill="${fg}" font-size="10">${escapeXml(metricLine)}</text>`,
        `<text x="${x + 8}" y="${y + 51}" fill="${fg}" font-size="9.5">${escapeXml(rec.epistemic_class)}</text>`,
        `<text x="${x + 8}" y="${y + 65}" fill="${fg}" font-size="9">${escapeXml(rec.licence)}</text>`,
        "</g>",
      ].join("");
    })
    .join("");

  const emptyNote =
    filtered.length === 0
      ? `<text x="${padX}" y="${headerH + 28}" fill="#183036" font-size="12">No SA3 records match the selected state/licence filter.</text>`
      : "";

  return [
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" role="img" aria-label="Australian Digital Health Equity SA3 Epistemic Tile Grid">`,
    "<defs>",
    '<pattern id="hatch-suppressed" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="8" height="8" fill="#e2e8f0"/><line x1="0" y1="0" x2="0" y2="8" stroke="#475569" stroke-width="2"/></pattern>',
    '<pattern id="hatch-unknown" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(-45)"><rect width="8" height="8" fill="#f1f5f9"/><line x1="0" y1="0" x2="0" y2="8" stroke="#64748b" stroke-width="2"/></pattern>',
    '<pattern id="hatch-low-support" width="10" height="10" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="10" height="10" fill="#fef3c7"/><line x1="0" y1="0" x2="0" y2="10" stroke="#92400e" stroke-width="2"/></pattern>',
    "</defs>",
    `<rect width="${width}" height="${height}" fill="#ffffff"/>`,
    `<rect x="0" y="0" width="${width}" height="34" fill="#183036"/>`,
    `<text x="${padX}" y="22" fill="#ffffff" font-size="11" font-weight="700">${escapeXml(banner)}</text>`,
    tiles,
    emptyNote,
    `<text x="${padX}" y="${height - 12}" fill="#2d4a50" font-size="10">Hatched tiles = suppressed / unknown / low_support (never zero-coerced). CC BY 4.0 and CC BY-NC-SA 4.0 separated.</text>`,
    "</svg>",
  ].join("");
}

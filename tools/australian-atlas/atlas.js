// SPDX-License-Identifier: Apache-2.0
// Zero-server offline Australian Digital Health Equity Atlas core module.
// Classic UMD script: runs directly over file:// in browsers (<script defer src="./atlas.js">)
// and imports cleanly in Node.js (zero network calls).

(function (root, factory) {
  const api = factory();
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
  root.AustralianAtlas = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const ATLAS_SCHEMA_VERSION = "0.1";
  const COUNTRY_CODE = "AU";
  const MAX_BUNDLE_BYTES = 10_000_000;
  const PMTILES_HEADER_BYTES = 127;

  const ALLOWED_EPISTEMIC_CLASSES = Object.freeze([
    "observed",
    "derived_descriptive",
    "modelled_scenario",
    "partial_id_bound",
    "suppressed",
    "unknown",
  ]);

  const OBSERVED_VALUE_EPISTEMIC_CLASSES = Object.freeze([
    "observed",
    "derived_descriptive",
    "modelled_scenario",
    "partial_id_bound",
  ]);

  const ALLOWED_VALUE_STATUSES = Object.freeze([
    "observed",
    "suppressed",
    "unknown",
    "low_support",
  ]);

  // Exact source-specific licence variants preserved from conductor/sources.json.
  // Never collapse PHIDU (CC BY-NC-SA 3.0 AU), ACCC (CC BY 2.5 AU), or
  // ACMA RRL (bespoke terms) into blanket CC BY 4.0 / CC BY-NC-SA 4.0 labels.
  const ADMITTED_LICENCE_PARTITIONS = Object.freeze({
    "CC BY 4.0": "cc_by_permissive",
    "CC BY 3.0 AU": "cc_by_permissive",
    "CC BY 3.0": "cc_by_permissive",
    "CC BY 2.5 AU": "cc_by_permissive",
    "CC0 1.0": "cc0_public_domain",
    "CC BY-SA 4.0": "share_alike",
    "CC BY-NC-SA 4.0": "non_commercial_share_alike",
    "CC BY-NC-SA 3.0 AU": "non_commercial_share_alike",
    "ACMA RRL bespoke licence": "bespoke_source_terms",
  });

  const ALLOWED_LICENCES = Object.freeze(
    Object.keys(ADMITTED_LICENCE_PARTITIONS),
  );

  const AUSTRALIAN_STATES = Object.freeze([
    "NSW",
    "VIC",
    "QLD",
    "SA",
    "WA",
    "TAS",
    "NT",
    "ACT",
  ]);

  const CARE_GEOGRAPHY_TYPES = Object.freeze(["ILOC", "IARE"]);
  const ALLOWED_GEOGRAPHY_TYPES = Object.freeze(["SA3", "ILOC", "IARE"]);

  const ACCESSIBLE_PALETTE = Object.freeze({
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
  const GEOGRAPHY_CODE_RES = Object.freeze({
    SA3: SA3_CODE_RE,
    IARE: /^[1-9]\d{5}$/,
    ILOC: /^[1-9]\d{6}$/,
  });
  const GEOGRAPHY_CODE_FIELDS = Object.freeze({
    SA3: "sa3_code",
    IARE: "iare_code",
    ILOC: "iloc_code",
  });
  const HEX_COLOR_RE = /^#[0-9a-fA-F]{6}$/;

  function extractGeographyCode(row, geoType) {
    const nativeField = GEOGRAPHY_CODE_FIELDS[geoType];
    const candidates = [];
    for (const key of [nativeField, "geography_code", "sa3_code"]) {
      if (
        Object.prototype.hasOwnProperty.call(row, key) &&
        row[key] !== undefined &&
        row[key] !== null
      ) {
        candidates.push([key, row[key]]);
      }
    }
    requireCond(
      candidates.length > 0,
      `Missing geography code for ${geoType} record (expected ${nativeField} or geography_code).`,
    );
    const firstVal = candidates[0][1];
    requireCond(
      typeof firstVal === "string",
      `Geography code for ${geoType} must be a string; got ${String(firstVal)}.`,
    );
    for (const [key, val] of candidates.slice(1)) {
      requireCond(
        val === firstVal,
        `Conflicting geography code fields for ${geoType}: ${candidates[0][0]}=${firstVal} vs ${key}=${String(val)}.`,
      );
    }
    const pattern = GEOGRAPHY_CODE_RES[geoType];
    requireCond(
      pattern.test(firstVal),
      `Invalid Australian ${geoType} code: ${firstVal}.`,
    );
    return firstVal;
  }

  function strictJsonParse(text) {
    let i = 0;
    const len = text.length;

    function fail(msg) {
      throw new Error(`Invalid JSON: ${msg} at index ${i}.`);
    }

    function skipWs() {
      while (i < len) {
        const ch = text.charCodeAt(i);
        if (ch === 32 || ch === 9 || ch === 10 || ch === 13) i += 1;
        else break;
      }
    }

    function parseString() {
      if (text[i] !== '"') fail("expected string");
      i += 1;
      let out = "";
      while (i < len) {
        const ch = text[i];
        if (ch === '"') {
          i += 1;
          return out;
        }
        const code = ch.charCodeAt(0);
        if (code < 0x20) fail("unescaped control character in string");
        if (ch === "\\") {
          i += 1;
          if (i >= len) fail("unterminated escape sequence");
          const esc = text[i];
          if (esc === '"' || esc === "\\" || esc === "/") {
            out += esc;
            i += 1;
          } else if (esc === "b") {
            out += "\b";
            i += 1;
          } else if (esc === "f") {
            out += "\f";
            i += 1;
          } else if (esc === "n") {
            out += "\n";
            i += 1;
          } else if (esc === "r") {
            out += "\r";
            i += 1;
          } else if (esc === "t") {
            out += "\t";
            i += 1;
          } else if (esc === "u") {
            const hex = text.slice(i + 1, i + 5);
            if (!/^[0-9a-fA-F]{4}$/.test(hex)) fail("invalid unicode escape");
            out += String.fromCharCode(parseInt(hex, 16));
            i += 5;
          } else {
            fail(`invalid escape character \\${esc}`);
          }
        } else {
          out += ch;
          i += 1;
        }
      }
      fail("unterminated string");
    }

    function parseNumber() {
      const start = i;
      if (text[i] === "-") i += 1;
      if (text[i] === "0") {
        i += 1;
      } else if (text[i] >= "1" && text[i] <= "9") {
        while (i < len && text[i] >= "0" && text[i] <= "9") i += 1;
      } else {
        fail("expected number");
      }
      if (text[i] === ".") {
        i += 1;
        if (!(text[i] >= "0" && text[i] <= "9")) fail("invalid fractional number");
        while (i < len && text[i] >= "0" && text[i] <= "9") i += 1;
      }
      if (text[i] === "e" || text[i] === "E") {
        i += 1;
        if (text[i] === "+" || text[i] === "-") i += 1;
        if (!(text[i] >= "0" && text[i] <= "9")) fail("invalid exponent");
        while (i < len && text[i] >= "0" && text[i] <= "9") i += 1;
      }
      const num = Number(text.slice(start, i));
      if (!Number.isFinite(num)) fail("non-finite JSON number");
      return num;
    }

    function parseObject() {
      i += 1; // '{'
      const obj = {};
      const seen = new Set();
      skipWs();
      if (text[i] === "}") {
        i += 1;
        return obj;
      }
      while (i < len) {
        skipWs();
        const key = parseString();
        if (seen.has(key)) {
          throw new Error(`Duplicate JSON key: ${JSON.stringify(key)}.`);
        }
        seen.add(key);
        skipWs();
        if (text[i] !== ":") fail("expected ':'");
        i += 1;
        const val = parseValue();
        Object.defineProperty(obj, key, {
          value: val,
          writable: true,
          enumerable: true,
          configurable: true,
        });
        skipWs();
        if (text[i] === ",") {
          i += 1;
          continue;
        }
        if (text[i] === "}") {
          i += 1;
          return obj;
        }
        fail("expected ',' or '}'");
      }
      fail("unterminated object");
    }

    function parseArray() {
      i += 1; // '['
      const arr = [];
      skipWs();
      if (text[i] === "]") {
        i += 1;
        return arr;
      }
      while (i < len) {
        arr.push(parseValue());
        skipWs();
        if (text[i] === ",") {
          i += 1;
          continue;
        }
        if (text[i] === "]") {
          i += 1;
          return arr;
        }
        fail("expected ',' or ']'");
      }
      fail("unterminated array");
    }

    function parseValue() {
      skipWs();
      if (i >= len) fail("unexpected end of input");
      const ch = text[i];
      if (ch === "{") return parseObject();
      if (ch === "[") return parseArray();
      if (ch === '"') return parseString();
      if (ch === "-" || (ch >= "0" && ch <= "9")) return parseNumber();
      if (text.startsWith("true", i)) {
        i += 4;
        return true;
      }
      if (text.startsWith("false", i)) {
        i += 5;
        return false;
      }
      if (text.startsWith("null", i)) {
        i += 4;
        return null;
      }
      fail(`unexpected token '${ch}'`);
    }

    const result = parseValue();
    skipWs();
    if (i !== len) fail("trailing content after JSON value");
    return result;
  }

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

  function sortObjectKeys(obj) {
    return Object.fromEntries(
      Object.entries(obj).sort(([a], [b]) => a.localeCompare(b)),
    );
  }

  function channelToLinear(hexPair) {
    const c = parseInt(hexPair, 16) / 255;
    return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
  }

  function relativeLuminance(hexColor) {
    requireCond(
      typeof hexColor === "string" && HEX_COLOR_RE.test(hexColor),
      `invalid hex color: ${String(hexColor)}`,
    );
    const r = channelToLinear(hexColor.slice(1, 3));
    const g = channelToLinear(hexColor.slice(3, 5));
    const b = channelToLinear(hexColor.slice(5, 7));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  }

  function contrastRatio(hexA, hexB) {
    const lumA = relativeLuminance(hexA);
    const lumB = relativeLuminance(hexB);
    const hi = Math.max(lumA, lumB);
    const lo = Math.min(lumA, lumB);
    return Math.round(((hi + 0.05) / (lo + 0.05)) * 100) / 100;
  }

  function validateCareReceipt(receipt) {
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

  function containsSyntheticToken(value) {
    return typeof value === "string" && value.toLowerCase().includes("synthetic");
  }

  function hasSyntheticProvenance(bundle) {
    if (!bundle || typeof bundle !== "object" || Array.isArray(bundle)) {
      return false;
    }
    if (
      containsSyntheticToken(bundle.data_origin) ||
      containsSyntheticToken(bundle.bundle_id)
    ) {
      return true;
    }
    if (Array.isArray(bundle.records)) {
      for (const rec of bundle.records) {
        if (
          rec &&
          typeof rec === "object" &&
          (containsSyntheticToken(rec.sa3_name) ||
            containsSyntheticToken(rec.source_family))
        ) {
          return true;
        }
      }
    }
    return false;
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
    requireCond(
      Number.isSafeInteger(val),
      "PMTiles 64-bit integer exceeds safe range.",
    );
    return val;
  }

  async function inspectPmTilesHeader(bytes) {
    requireCond(
      bytes instanceof Uint8Array && bytes.length >= PMTILES_HEADER_BYTES,
      `PMTiles archive header must be at least ${PMTILES_HEADER_BYTES} bytes.`,
    );
    const magic = new TextDecoder("ascii").decode(bytes.subarray(0, 7));
    requireCond(magic === "PMTiles", "Invalid PMTiles magic bytes.");
    const specVersion = bytes[7];
    requireCond(
      specVersion === 3,
      `Unsupported PMTiles version: ${specVersion}.`,
    );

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
    requireCond(
      internalCompression !== undefined,
      "Unknown internal compression.",
    );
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

  function evaluatePlatinumChecklist(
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
    const licenceCounts = {};
    const partitionClassCounts = {};
    const statusCounts = {
      observed: 0,
      suppressed: 0,
      unknown: 0,
      low_support: 0,
    };
    const epistemicCounts = {};
    const suppressedByStratum = {};
    const stateHasPublishedTotal = new Set(
      Array.isArray(bundle.published_state_totals)
        ? bundle.published_state_totals
        : [],
    );

    let careRowsCount = 0;

    for (const row of bundle.records) {
      requireCond(
        row && typeof row === "object" && !Array.isArray(row),
        "Each Atlas record must be an object.",
      );
      const geoType =
        row.geography_type === undefined ? "SA3" : row.geography_type;
      requireCond(
        typeof geoType === "string" &&
          ALLOWED_GEOGRAPHY_TYPES.includes(geoType),
        `Unsupported geography_type: ${String(geoType)}.`,
      );

      const sa3 = extractGeographyCode(row, geoType);
      const geoKey = `${geoType}:${sa3}`;
      requireCond(
        !seenSa3.has(geoKey),
        `Duplicate ${geoType} code in bundle: ${sa3}.`,
      );
      seenSa3.add(geoKey);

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

      const eclass = row.epistemic_class;
      if (eclass === "causal_estimate") {
        throw new Error(
          "causal_estimate is refused while TRACK-11 remains not_estimable.",
        );
      }
      requireCond(
        typeof eclass === "string" && ALLOWED_EPISTEMIC_CLASSES.includes(eclass),
        `Unsupported epistemic_class for ${sa3}: ${String(eclass)}.`,
      );

      // Bidirectional consistency between value_status and epistemic_class:
      // suppressed/unknown records cannot pass with observed numeric metrics.
      if (vstatus === "suppressed" || eclass === "suppressed") {
        requireCond(
          vstatus === "suppressed" && eclass === "suppressed",
          `Conflicting value_status (${vstatus}) and epistemic_class (${eclass}) for ${sa3}.`,
        );
      } else if (vstatus === "unknown" || eclass === "unknown") {
        requireCond(
          vstatus === "unknown" && eclass === "unknown",
          `Conflicting value_status (${vstatus}) and epistemic_class (${eclass}) for ${sa3}.`,
        );
      } else {
        requireCond(
          OBSERVED_VALUE_EPISTEMIC_CLASSES.includes(eclass),
          `Conflicting value_status (${vstatus}) and epistemic_class (${eclass}) for ${sa3}.`,
        );
      }

      statusCounts[vstatus] += 1;
      epistemicCounts[eclass] = (epistemicCounts[eclass] || 0) + 1;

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
          throw new Error(
            `Suppressed/unknown SA3 ${sa3} must keep null values (never zero-coerced).`,
          );
        }
        if (vstatus === "suppressed") {
          const stratumKey = `${state}:${geoType}`;
          suppressedByStratum[stratumKey] =
            (suppressedByStratum[stratumKey] || 0) + 1;
        }
      }

      const licence = row.licence;
      requireCond(
        typeof licence === "string" &&
          Object.prototype.hasOwnProperty.call(
            ADMITTED_LICENCE_PARTITIONS,
            licence,
          ),
        `Unsupported licence for ${sa3}: ${String(licence)}.`,
      );
      licenceCounts[licence] = (licenceCounts[licence] || 0) + 1;
      const pclass = ADMITTED_LICENCE_PARTITIONS[licence];
      partitionClassCounts[pclass] = (partitionClassCounts[pclass] || 0) + 1;

      if (CARE_GEOGRAPHY_TYPES.includes(geoType)) {
        careRowsCount += 1;
      }
    }

    const sortedLicenceCounts = sortObjectKeys(licenceCounts);
    const sortedPartitionClasses = sortObjectKeys(partitionClassCounts);
    const distinctLicences = Object.keys(sortedLicenceCounts);

    // Secondary suppression non-reconstructability check within compatible
    // (state, geography_type) strata so cross-scale cells (e.g. ILOC vs SA3)
    // cannot mask an isolated suppressed cell.
    const reconstructableStrata = Object.entries(suppressedByStratum)
      .filter(([, cnt]) => cnt === 1)
      .map(([stratum]) => stratum)
      .filter((stratum) => stateHasPublishedTotal.has(stratum.split(":")[0]))
      .sort();
    const reconstructableStates = Array.from(
      new Set(reconstructableStrata.map((stratum) => stratum.split(":")[0])),
    ).sort();

    const declaredLicence = bundle.declared_bundle_licence;
    let headerMatchesRecords = false;
    if (distinctLicences.length > 1) {
      headerMatchesRecords = declaredLicence === "separated_by_record";
    } else if (distinctLicences.length === 1) {
      headerMatchesRecords =
        declaredLicence === "separated_by_record" ||
        declaredLicence === distinctLicences[0];
    }
    const licenceSeparated =
      bundle.licence_separation_enforced === true && headerMatchesRecords;

    const syntheticFlagValid = typeof bundle.synthetic_demonstration === "boolean";
    const dataOrigin =
      typeof bundle.data_origin === "string" ? bundle.data_origin.trim() : "";
    const dataOriginValid = dataOrigin.length > 0;
    const provenanceIsSynthetic = hasSyntheticProvenance(bundle);
    const originHasSynthetic = containsSyntheticToken(dataOrigin);
    const syntheticProvenanceConsistent =
      syntheticFlagValid &&
      dataOriginValid &&
      (provenanceIsSynthetic
        ? bundle.synthetic_demonstration === true && originHasSynthetic
        : bundle.synthetic_demonstration === false || originHasSynthetic);

    const effectiveReceipt =
      careGovernanceReceipt || bundle.care_governance_receipt || null;
    const careReceiptValid = validateCareReceipt(effectiveReceipt);
    const careHold = careRowsCount > 0 && !careReceiptValid;

    const gate1 = {
      gate: "licence_separation",
      passed: licenceSeparated,
      distinct_licences: distinctLicences,
      detail: licenceSeparated
        ? distinctLicences.length > 1
          ? `Exact source-specific licences separated (${distinctLicences.join(", ")}).`
          : `Single-licence bundle verified (${distinctLicences[0]}).`
        : "Declared bundle licence does not preserve exact source-specific licence separation.",
    };
    const gate2 = {
      gate: "non_reconstructable_suppression",
      passed: reconstructableStrata.length === 0,
      reconstructable_states: reconstructableStates,
      reconstructable_strata: reconstructableStrata,
      detail:
        reconstructableStrata.length === 0
          ? "No zero-coerced or single-cell reconstructable suppressions."
          : `Reconstructable single-cell suppression in: ${reconstructableStrata.join(", ")}.`,
    };
    const gate3 = {
      gate: "epistemic_badge",
      passed: syntheticProvenanceConsistent,
      synthetic_provenance_consistent: syntheticProvenanceConsistent,
      detail: !syntheticProvenanceConsistent
        ? "synthetic_demonstration flag contradicts bundle data_origin/provenance."
        : bundle.synthetic_demonstration
          ? "Epistemic classes verified; synthetic_demonstration=true consistent with provenance."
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
      licence_counts: sortedLicenceCounts,
      licence_partition_classes: sortedPartitionClasses,
      value_status_counts: statusCounts,
      epistemic_class_counts: sortObjectKeys(epistemicCounts),
      suppressed_coerced_to_zero: false,
      synthetic_demonstration: bundle.synthetic_demonstration === true,
      ...baseHolds(),
    };
  }

  async function inspectAtlasBundle(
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
    const bundle = strictJsonParse(text);
    const checklist = evaluatePlatinumChecklist(bundle, {
      careGovernanceReceipt,
    });

    return {
      sha256,
      bytes: bytes.length,
      bundle_id: String(bundle.bundle_id || "unnamed-offline-bundle"),
      data_origin: String(bundle.data_origin || "user_supplied_offline_bundle"),
      licence_partitions: { ...checklist.licence_counts },
      platinum_checklist: checklist,
    };
  }

  function buildSyntheticAustralianDemoBundle() {
    return {
      schema_version: ATLAS_SCHEMA_VERSION,
      bundle_id: "au-sa3-synthetic-atlas-demo-v1",
      country_code: COUNTRY_CODE,
      synthetic_demonstration: true,
      data_origin: "synthetic_benchmark_not_empirical_au_data",
      licence_separation_enforced: true,
      declared_bundle_licence: "separated_by_record",
      published_state_totals: [
        "NSW",
        "VIC",
        "QLD",
        "SA",
        "WA",
        "TAS",
        "NT",
        "ACT",
      ],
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
          licence: "CC BY-NC-SA 3.0 AU",
          source_family: "SRC_G06_PHIDU_SCENARIO",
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
          licence: "CC BY 2.5 AU",
          source_family: "ACCC_SITE_INVENTORY_CATALOGUE",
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
          licence: "ACMA RRL bespoke licence",
          source_family: "ACMA_RRL_TECHNICAL",
        },
        {
          iloc_code: "3150101",
          geography_code: "3150101",
          sa3_name: "Far North (Synthetic CARE Demo)",
          state: "QLD",
          geography_type: "ILOC",
          value_status: "suppressed",
          epistemic_class: "suppressed",
          health_deficit: null,
          digital_gap: null,
          licence: "CC BY-NC-SA 3.0 AU",
          source_family: "TARGET_17_CARE_DEMO",
        },
        {
          iloc_code: "3150401",
          geography_code: "3150401",
          sa3_name: "Cape York (Synthetic CARE Demo)",
          state: "QLD",
          geography_type: "ILOC",
          value_status: "suppressed",
          epistemic_class: "suppressed",
          health_deficit: null,
          digital_gap: null,
          licence: "CC BY-NC-SA 3.0 AU",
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
          sa3_code: "31503",
          sa3_name: "Outback - South (Synthetic)",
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
          source_family: "ADII_SCENARIO",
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

  function buildAtlasScene(
    records,
    {
      stateFilter = "ALL",
      licenceFilter = "ALL",
      synthetic = true,
      carePromotionHold = true,
    } = {},
  ) {
    const filtered = records.filter((r) => {
      if (stateFilter !== "ALL" && r.state !== stateFilter) return false;
      if (licenceFilter !== "ALL" && r.licence !== licenceFilter) return false;
      return true;
    });

    const cols = 4;
    const tileW = 186;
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

    const tiles = filtered.map((rec, idx) => {
      const col = idx % cols;
      const row = Math.floor(idx / cols);
      const x = padX + col * (tileW + gap);
      const y = headerH + row * (tileH + gap);
      const metricLine =
        rec.health_deficit === null
          ? `${rec.value_status.toUpperCase()} (null)`
          : `HD ${rec.health_deficit.toFixed(2)} · DG ${rec.digital_gap.toFixed(2)}`;
      const isCareStratum = CARE_GEOGRAPHY_TYPES.includes(rec.geography_type);
      const careTag = isCareStratum
        ? carePromotionHold
          ? " · CARE HOLD"
          : " · CARE GOVERNED"
        : "";
      const displayCode = String(
        rec.geography_code || rec.iloc_code || rec.iare_code || rec.sa3_code,
      );
      return {
        x,
        y,
        width: tileW,
        height: tileH,
        fill: tileFill(rec),
        fg: tileTextColor(rec),
        ariaLabel: `${displayCode} ${rec.state} ${rec.value_status}${careTag}`,
        titleLine: `${displayCode} · ${rec.state}${careTag}`,
        metricLine,
        epistemicLine: String(rec.epistemic_class),
        licenceLine: String(rec.licence),
      };
    });

    return {
      width,
      height,
      padX,
      headerH,
      banner,
      tiles,
      emptyNote:
        filtered.length === 0
          ? "No SA3 records match the selected state/licence filter."
          : null,
      footer:
        "Hatched tiles = suppressed / unknown / low_support (never zero-coerced). Exact source-specific licences separated.",
    };
  }

  function renderAtlasSvg(records, options = {}) {
    const scene = buildAtlasScene(records, options);
    const tiles = scene.tiles
      .map((tile) =>
        [
          `<g role="listitem" aria-label="${escapeXml(tile.ariaLabel)}">`,
          `<rect x="${tile.x}" y="${tile.y}" width="${tile.width}" height="${tile.height}" rx="6" fill="${tile.fill}" stroke="#183036" stroke-width="1.2"/>`,
          `<text x="${tile.x + 8}" y="${tile.y + 18}" fill="${tile.fg}" font-size="11" font-weight="700">${escapeXml(tile.titleLine)}</text>`,
          `<text x="${tile.x + 8}" y="${tile.y + 35}" fill="${tile.fg}" font-size="10">${escapeXml(tile.metricLine)}</text>`,
          `<text x="${tile.x + 8}" y="${tile.y + 51}" fill="${tile.fg}" font-size="9.5">${escapeXml(tile.epistemicLine)}</text>`,
          `<text x="${tile.x + 8}" y="${tile.y + 65}" fill="${tile.fg}" font-size="9">${escapeXml(tile.licenceLine)}</text>`,
          "</g>",
        ].join(""),
      )
      .join("");

    const emptyNote = scene.emptyNote
      ? `<text x="${scene.padX}" y="${scene.headerH + 28}" fill="#183036" font-size="12">${escapeXml(scene.emptyNote)}</text>`
      : "";

    return [
      `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${scene.width} ${scene.height}" width="${scene.width}" height="${scene.height}" role="img" aria-label="Australian Digital Health Equity SA3 Epistemic Tile Grid">`,
      "<defs>",
      '<pattern id="hatch-suppressed" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="8" height="8" fill="#e2e8f0"/><line x1="0" y1="0" x2="0" y2="8" stroke="#475569" stroke-width="2"/></pattern>',
      '<pattern id="hatch-unknown" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(-45)"><rect width="8" height="8" fill="#f1f5f9"/><line x1="0" y1="0" x2="0" y2="8" stroke="#64748b" stroke-width="2"/></pattern>',
      '<pattern id="hatch-low-support" width="10" height="10" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="10" height="10" fill="#fef3c7"/><line x1="0" y1="0" x2="0" y2="10" stroke="#92400e" stroke-width="2"/></pattern>',
      "</defs>",
      `<rect width="${scene.width}" height="${scene.height}" fill="#ffffff"/>`,
      `<rect x="0" y="0" width="${scene.width}" height="34" fill="#183036"/>`,
      `<text x="${scene.padX}" y="22" fill="#ffffff" font-size="11" font-weight="700">${escapeXml(scene.banner)}</text>`,
      tiles,
      emptyNote,
      `<text x="${scene.padX}" y="${scene.height - 12}" fill="#2d4a50" font-size="10">${escapeXml(scene.footer)}</text>`,
      "</svg>",
    ].join("");
  }

  return {
    ATLAS_SCHEMA_VERSION,
    COUNTRY_CODE,
    MAX_BUNDLE_BYTES,
    PMTILES_HEADER_BYTES,
    ALLOWED_EPISTEMIC_CLASSES,
    OBSERVED_VALUE_EPISTEMIC_CLASSES,
    ALLOWED_VALUE_STATUSES,
    ADMITTED_LICENCE_PARTITIONS,
    ALLOWED_LICENCES,
    AUSTRALIAN_STATES,
    CARE_GEOGRAPHY_TYPES,
    ALLOWED_GEOGRAPHY_TYPES,
    ACCESSIBLE_PALETTE,
    relativeLuminance,
    contrastRatio,
    validateCareReceipt,
    hasSyntheticProvenance,
    inspectPmTilesHeader,
    strictJsonParse,
    evaluatePlatinumChecklist,
    inspectAtlasBundle,
    buildSyntheticAustralianDemoBundle,
    buildAtlasScene,
    renderAtlasSvg,
  };
});

// SPDX-License-Identifier: Apache-2.0
// DOM controller for the zero-server offline Australian Digital Health Equity Atlas.

import {
  buildSyntheticAustralianDemoBundle,
  evaluatePlatinumChecklist,
  inspectAtlasBundle,
  inspectPmTilesHeader,
  MAX_BUNDLE_BYTES,
  PMTILES_HEADER_BYTES,
  renderAtlasSvg,
} from "./atlas.mjs";

const stateSelect = document.querySelector("#state-filter");
const licenceSelect = document.querySelector("#licence-filter");
const atlasCanvas = document.querySelector("#atlas-svg");
const checklistOutput = document.querySelector("#checklist-output");
const bundleInput = document.querySelector("#bundle-file");
const bundleStatus = document.querySelector("#bundle-status");
const pmtilesInput = document.querySelector("#pmtiles-file");
const pmtilesStatus = document.querySelector("#pmtiles-status");
const pmtilesOutput = document.querySelector("#pmtiles-output");

let activeBundle = buildSyntheticAustralianDemoBundle();

function renderActiveBundle(extraMeta = null) {
  const stateFilter = stateSelect.value;
  const licenceFilter = licenceSelect.value;
  const checklist = evaluatePlatinumChecklist(activeBundle);

  const svgText = renderAtlasSvg(activeBundle.records, {
    stateFilter,
    licenceFilter,
    synthetic: activeBundle.synthetic_demonstration === true,
  });
  const doc = new DOMParser().parseFromString(svgText, "image/svg+xml");
  atlasCanvas.replaceChildren(document.importNode(doc.documentElement, true));

  const summary = extraMeta
    ? { ...extraMeta, platinum_checklist: checklist }
    : {
        bundle_id: activeBundle.bundle_id,
        data_origin: activeBundle.data_origin,
        platinum_checklist: checklist,
      };
  checklistOutput.textContent = JSON.stringify(summary, null, 2);
}

stateSelect.addEventListener("change", () => renderActiveBundle());
licenceSelect.addEventListener("change", () => renderActiveBundle());

bundleInput.addEventListener("change", async () => {
  const file = bundleInput.files[0];
  if (!file) {
    bundleStatus.textContent = "Showing built-in synthetic AU demonstration bundle.";
    return;
  }
  bundleInput.disabled = true;
  bundleStatus.textContent = "Validating local SA3 Atlas bundle…";
  try {
    if (file.size > MAX_BUNDLE_BYTES) {
      throw new Error(`Choose a JSON bundle of up to ${MAX_BUNDLE_BYTES} bytes.`);
    }
    const bytes = new Uint8Array(await file.arrayBuffer());
    const report = await inspectAtlasBundle(bytes);
    activeBundle = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes));
    renderActiveBundle({
      sha256: report.sha256,
      bytes: report.bytes,
      bundle_id: report.bundle_id,
      data_origin: report.data_origin,
      licence_partitions: report.licence_partitions,
    });
    bundleStatus.textContent = report.platinum_checklist.platinum_ready
      ? "Local bundle validated. All four conceptual Platinum gates passed."
      : "Local bundle validated with active Platinum/CARE holds.";
  } catch (error) {
    bundleStatus.textContent = "Bundle refused: " + error.message;
  } finally {
    bundleInput.disabled = false;
  }
});

pmtilesInput.addEventListener("change", async () => {
  const file = pmtilesInput.files[0];
  pmtilesOutput.textContent = "";
  if (!file) {
    pmtilesStatus.textContent = "Choose a local PMTiles v3 archive to inspect its header.";
    return;
  }
  pmtilesInput.disabled = true;
  pmtilesStatus.textContent = "Reading local PMTiles v3 header bytes…";
  try {
    const slice = file.slice(0, PMTILES_HEADER_BYTES);
    const bytes = new Uint8Array(await slice.arrayBuffer());
    const report = await inspectPmTilesHeader(bytes);
    pmtilesOutput.textContent = JSON.stringify(report, null, 2);
    pmtilesStatus.textContent =
      "PMTiles v3 header verified offline. No tile bytes left your browser.";
  } catch (error) {
    pmtilesStatus.textContent = "PMTiles archive refused: " + error.message;
  } finally {
    pmtilesInput.disabled = false;
  }
});

renderActiveBundle();

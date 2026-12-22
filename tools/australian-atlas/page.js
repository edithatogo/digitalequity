// SPDX-License-Identifier: Apache-2.0
// Classic browser DOM controller for the zero-server offline Australian Atlas.
// Works directly from disk (file://) without CORS/module failures and builds
// SVG DOM nodes via createElementNS/textContent (zero HTML/XML string parsing).

(function () {
  "use strict";

  const atlas = globalThis.AustralianAtlas;
  if (!atlas) {
    throw new Error("AustralianAtlas core script failed to load.");
  }

  const SVG_NS = "http://www.w3.org/2000/svg";

  const stateSelect = document.querySelector("#state-filter");
  const licenceSelect = document.querySelector("#licence-filter");
  const atlasCanvas = document.querySelector("#atlas-svg");
  const checklistOutput = document.querySelector("#checklist-output");
  const bundleInput = document.querySelector("#bundle-file");
  const bundleStatus = document.querySelector("#bundle-status");
  const pmtilesInput = document.querySelector("#pmtiles-file");
  const pmtilesStatus = document.querySelector("#pmtiles-status");
  const pmtilesOutput = document.querySelector("#pmtiles-output");

  let activeBundle = atlas.buildSyntheticAustralianDemoBundle();
  let activeMeta = null;

  function svgEl(tag, attrs, text) {
    const node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        node.setAttribute(k, String(v));
      }
    }
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  function addHatchPattern(defs, id, size, angle, bg, stroke) {
    const pattern = svgEl("pattern", {
      id,
      width: size,
      height: size,
      patternUnits: "userSpaceOnUse",
      patternTransform: `rotate(${angle})`,
    });
    pattern.appendChild(
      svgEl("rect", { width: size, height: size, fill: bg }),
    );
    pattern.appendChild(
      svgEl("line", {
        x1: 0,
        y1: 0,
        x2: 0,
        y2: size,
        stroke,
        "stroke-width": 2,
      }),
    );
    defs.appendChild(pattern);
  }

  function buildSvgElement(scene) {
    const svg = svgEl("svg", {
      xmlns: SVG_NS,
      viewBox: `0 0 ${scene.width} ${scene.height}`,
      width: scene.width,
      height: scene.height,
      role: "img",
      "aria-label": "Australian Digital Health Equity SA3 Epistemic Tile Grid",
    });

    const defs = svgEl("defs");
    addHatchPattern(defs, "hatch-suppressed", 8, 45, "#e2e8f0", "#475569");
    addHatchPattern(defs, "hatch-unknown", 8, -45, "#f1f5f9", "#64748b");
    addHatchPattern(defs, "hatch-low-support", 10, 45, "#fef3c7", "#92400e");
    svg.appendChild(defs);

    svg.appendChild(
      svgEl("rect", {
        width: scene.width,
        height: scene.height,
        fill: "#ffffff",
      }),
    );
    svg.appendChild(
      svgEl("rect", {
        x: 0,
        y: 0,
        width: scene.width,
        height: 34,
        fill: "#183036",
      }),
    );
    svg.appendChild(
      svgEl(
        "text",
        {
          x: scene.padX,
          y: 22,
          fill: "#ffffff",
          "font-size": 11,
          "font-weight": 700,
        },
        scene.banner,
      ),
    );

    for (const tile of scene.tiles) {
      const group = svgEl("g", {
        role: "listitem",
        "aria-label": tile.ariaLabel,
      });
      group.appendChild(
        svgEl("rect", {
          x: tile.x,
          y: tile.y,
          width: tile.width,
          height: tile.height,
          rx: 6,
          fill: tile.fill,
          stroke: "#183036",
          "stroke-width": 1.2,
        }),
      );
      group.appendChild(
        svgEl(
          "text",
          {
            x: tile.x + 8,
            y: tile.y + 18,
            fill: tile.fg,
            "font-size": 11,
            "font-weight": 700,
          },
          tile.titleLine,
        ),
      );
      group.appendChild(
        svgEl(
          "text",
          {
            x: tile.x + 8,
            y: tile.y + 35,
            fill: tile.fg,
            "font-size": 10,
          },
          tile.metricLine,
        ),
      );
      group.appendChild(
        svgEl(
          "text",
          {
            x: tile.x + 8,
            y: tile.y + 51,
            fill: tile.fg,
            "font-size": 9.5,
          },
          tile.epistemicLine,
        ),
      );
      group.appendChild(
        svgEl(
          "text",
          {
            x: tile.x + 8,
            y: tile.y + 65,
            fill: tile.fg,
            "font-size": 9,
          },
          tile.licenceLine,
        ),
      );
      svg.appendChild(group);
    }

    if (scene.emptyNote) {
      svg.appendChild(
        svgEl(
          "text",
          {
            x: scene.padX,
            y: scene.headerH + 28,
            fill: "#183036",
            "font-size": 12,
          },
          scene.emptyNote,
        ),
      );
    }

    svg.appendChild(
      svgEl(
        "text",
        {
          x: scene.padX,
          y: scene.height - 12,
          fill: "#2d4a50",
          "font-size": 10,
        },
        scene.footer,
      ),
    );
    return svg;
  }

  function syncLicenceFilterOptions(licenceCounts) {
    const previous = licenceSelect.value || "ALL";
    const variants = Object.keys(licenceCounts).sort((a, b) =>
      a.localeCompare(b),
    );
    const options = [];
    const allOpt = document.createElement("option");
    allOpt.value = "ALL";
    allOpt.textContent = "All (separated by exact licence)";
    options.push(allOpt);
    for (const variant of variants) {
      const opt = document.createElement("option");
      opt.value = variant;
      opt.textContent = `${variant} (${licenceCounts[variant]})`;
      options.push(opt);
    }
    licenceSelect.replaceChildren(...options);
    licenceSelect.value = variants.includes(previous) ? previous : "ALL";
  }

  function renderActiveBundle(extraMeta) {
    if (extraMeta !== undefined) {
      activeMeta = extraMeta;
    }
    const checklist = atlas.evaluatePlatinumChecklist(activeBundle);
    syncLicenceFilterOptions(checklist.licence_counts);

    const stateFilter = stateSelect.value;
    const licenceFilter = licenceSelect.value;
    const careGate = checklist.gates.find(
      (g) => g.gate === "care_governance_receipt",
    );
    const carePromotionHold = careGate ? careGate.public_promotion_hold : true;
    const showSyntheticBanner =
      checklist.synthetic_demonstration ||
      atlas.hasSyntheticProvenance(activeBundle);

    const scene = atlas.buildAtlasScene(activeBundle.records, {
      stateFilter,
      licenceFilter,
      synthetic: showSyntheticBanner,
      carePromotionHold,
    });
    atlasCanvas.replaceChildren(buildSvgElement(scene));

    const summary = activeMeta
      ? { ...activeMeta, platinum_checklist: checklist }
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
      bundleStatus.textContent =
        "Showing built-in synthetic AU demonstration bundle.";
      return;
    }
    bundleInput.disabled = true;
    bundleStatus.textContent = "Validating local SA3 Atlas bundle…";
    try {
      if (file.size > atlas.MAX_BUNDLE_BYTES) {
        throw new Error(
          `Choose a JSON bundle of up to ${atlas.MAX_BUNDLE_BYTES} bytes.`,
        );
      }
      const bytes = new Uint8Array(await file.arrayBuffer());
      const report = await atlas.inspectAtlasBundle(bytes);
      activeBundle = atlas.strictJsonParse(
        new TextDecoder("utf-8", { fatal: true }).decode(bytes),
      );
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
      pmtilesStatus.textContent =
        "Choose a local PMTiles v3 archive to inspect its header.";
      return;
    }
    pmtilesInput.disabled = true;
    pmtilesStatus.textContent = "Reading local PMTiles v3 header bytes…";
    try {
      const slice = file.slice(0, atlas.PMTILES_HEADER_BYTES);
      const bytes = new Uint8Array(await slice.arrayBuffer());
      const report = await atlas.inspectPmTilesHeader(bytes);
      pmtilesOutput.textContent = JSON.stringify(report, null, 2);
      pmtilesStatus.textContent =
        "PMTiles v3 header verified offline. No tile bytes left your browser.";
    } catch (error) {
      pmtilesStatus.textContent = "PMTiles archive refused: " + error.message;
    } finally {
      pmtilesInput.disabled = false;
    }
  });

  renderActiveBundle(null);
})();

// SPDX-License-Identifier: Apache-2.0
// A real offline browser. The file origin is tested on the supported Linux runner.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { chromium } from "playwright-core";

const [dir, mode = "disk", capture] = process.argv.slice(2);
assert(["memory", "disk"].includes(mode));
const paths = new Map([
  ["index.html", "text/html"], ["explore.js", "text/javascript"], ["explore.css", "text/css"],
  ["engine.js", "text/javascript"]
]);
for (const name of paths.keys()) readFileSync(join(dir, name));
const browser = await chromium.launch({executablePath: "/usr/bin/chromium", args: ["--disable-background-networking"]});
try {
  const context = await browser.newContext({offline: true, serviceWorkers: "block"});
  const extra = [], errors = [];
  await context.route(/^https?:/, async route => {
    const url = new URL(route.request().url());
    const name = url.pathname.slice(1);
    if (mode === "memory" && url.origin === "https://atlas.invalid" && paths.has(name)) {
      return route.fulfill({contentType: paths.get(name), body: readFileSync(join(dir, name))});
    }
    extra.push(url.href);
    await route.abort();
  });
  const page = await context.newPage();
  page.on("pageerror", e => errors.push(e.message));
  page.on("console", m => { if (m.type() === "error") errors.push(m.text().slice(0, 200)); });
  const url = mode === "memory" ? "https://atlas.invalid/index.html" : pathToFileURL(resolve(dir, "index.html")).href;
  await page.goto(url);
  await page.waitForFunction(() => ["ready", "error"].includes(document.body.dataset.state), null, {timeout: 45000});
  assert.equal(await page.getAttribute("body", "data-state"), "ready", await page.textContent("#status"));
  const links = await page.locator("a").evaluateAll(anchors =>
    anchors.map(a => [a.getAttribute("href"), a.hasAttribute("download")]));
  assert.deepEqual(links, [
    ["inspector/index.html", false],
    ["synthetic-areas.pmtiles", true],
    ["NOTICES.txt", false]
  ]);
  for (const [name] of links) assert(readFileSync(join(dir, name)).length > 0);
  assert.equal(await page.locator("#map .area").count(), 6);
  assert.equal(await page.locator("#rows button").count(), 6);
  assert.equal(await page.textContent("#mean"), "0.285");
  assert.equal(await page.textContent("#n"), "2 / 6");
  assert.equal(await page.textContent("#engine"), "DuckDB v1.4.3");
  assert.match(await page.textContent("#query"), /SELECT/);
  for (const viewport of [{width: 1330, height: 940}, {width: 375, height: 810}, {width: 320, height: 704}]) {
    await page.setViewportSize(viewport);
    assert(await page.evaluate(() => document.body.scrollWidth <= innerWidth));
    if (capture) await page.screenshot({path: join(capture, "atlas-" + viewport.width + ".png"), fullPage: true});
  }
  await page.setViewportSize({width: 1330, height: 950});
  await page.locator("#digital").click();
  await page.waitForFunction(() => document.querySelector("#mean").textContent === "0.600");
  await page.locator("[data-code='39903']").first().click();
  assert.equal(await page.textContent("#selected-value"), "Suppressed");
  await page.locator("#health").click();
  await page.waitForFunction(() => document.querySelector("#mean").textContent === "0.285");
  await page.locator("#filter").selectOption("low_support");
  await page.waitForFunction(() => document.querySelector("#n").textContent === "0 / 1");
  assert.equal(await page.textContent("#mean"), "—");
  assert.equal(await page.textContent("#selected-value"), "Low support");
  await page.locator("#filter").selectOption("observed");
  await page.waitForFunction(() => document.querySelector("#n").textContent === "2 / 2");
  assert.equal(await page.locator("#rows button").count(), 2);
  await page.locator("#rows button").first().click();
  assert.equal(await page.textContent("#selected-value"), "0.00");
  await page.locator("#reset").click();
  await page.waitForFunction(() => document.querySelector("#n").textContent === "2 / 6");
  await page.locator("#map [data-code='39905']").press("Enter");
  assert.equal(await page.textContent("#selected-value"), "Unknown");
  await page.locator("#filter").selectOption("suppressed");
  await page.waitForFunction(() => document.querySelector("#n").textContent === "0 / 2");
  assert.equal(await page.textContent("#mean"), "—");
  assert.equal(await page.locator("#map [role='button']").count(), 2);
  assert.equal(await page.locator("#rows [aria-pressed='true']").count(), 1);
  assert.match(await page.textContent("#query"), /WHERE status = 'suppressed'/);
  // Check every status under each metric, including the exact area membership.
  const subsets = [
    ["all", ["39901", "39902", "39903", "39904", "39905", "39906"], 2],
    ["observed", ["39901", "39902"], 2], ["suppressed", ["39903", "39904"], 0],
    ["unknown", ["39905"], 0], ["low_support", ["39906"], 0],
  ];
  let scenarios = 0;
  for (const [id, average, values] of [["health", "0.285", ["0.00", "0.57"]],
                                       ["digital", "0.600", ["0.42", "0.78"]]]) {
    await page.locator("#" + id).click();
    for (const [filter, expected, n] of subsets) {
      await page.locator("#filter").selectOption(filter);
      await page.waitForFunction(() => document.body.dataset.state === "ready");
      assert.equal(await page.getAttribute("#" + id, "aria-pressed"), "true");
      assert.equal(await page.textContent("#n"), n + " / " + expected.length);
      assert.equal(await page.textContent("#mean"), n ? average : "—");
      const codes = await page.locator("#rows button").evaluateAll(nodes => nodes.map(b => b.dataset.code));
      assert.deepEqual(codes, expected);
      const scores = [...values, "Suppressed", "Suppressed", "Unknown", "Low support"];
      assert.deepEqual(await page.locator("#rows button span").allTextContents(),
                       codes.map(code => scores[Number(code) - 39901]));
      scenarios++;
    }
  }
  // Test accidental corruption of either embedded resource before any result is shown.
  await page.addInitScript(() => {
    Object.defineProperty(globalThis, "atlasRuntime", {
      configurable: true,
      set(value) {
        value[location.hash.slice(1)] = "AAAA";
        Object.defineProperty(globalThis, "atlasRuntime", {value, configurable: true});
      }
    });
  });
  for (const [resource, reason] of [["tiles", "Unexpected tile archive"], ["wasm", "Unexpected database module"]]) {
    await page.goto("about:blank");
    await page.goto(url + "#" + resource);
    await page.waitForFunction(() => document.body.dataset.state === "error");
    assert((await page.textContent("#status")).includes(reason));
    assert.equal(await page.isVisible(".workspace"), false);
    assert.equal(await page.isVisible("details"), false);
  }
  assert.deepEqual(errors, []);
  assert.deepEqual(extra, []);
  console.log(JSON.stringify({status: "passed", origin: mode, engine: "v1.4.3", areas: 6,
    metric_status_cases: scenarios, refusals: 2, remote_requests: extra.length, synthetic: true,
    publication_authorised: false}));
} finally {
  await browser.close();
}

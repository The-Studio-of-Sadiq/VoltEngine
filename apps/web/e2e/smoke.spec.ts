import { expect, test, type Page } from "@playwright/test";

/** E2E smoke gate: the interactions from the desktop audit (issue #1) plus
 *  core workflows. Each test would have caught the P0 white-screen crash. */

async function gotoApp(page: Page): Promise<void> {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");
  await expect(page.locator(".titlebar")).toBeVisible();
  await expect
    .poll(() => page.locator(".react-flow__node").count(), { timeout: 30_000 })
    .toBeGreaterThan(0);
  expect(errors, `page errors on load: ${errors.join("; ")}`).toEqual([]);
}

/** Place a busbar the way a person does: pick it, then click empty drawing. */
async function addBusbar(page: Page): Promise<void> {
  await page.locator('.palette-item[data-kind="bus"]').click();
  await page.locator(".react-flow__pane").click({ position: { x: 120, y: 90 } });
}

/** Pick a menu command from the title bar. */
async function menu(page: Page, name: string, item: string): Promise<void> {
  await page.locator(".app-menu > summary", { hasText: name }).click();
  await page.locator(".app-menu[open] .menu-dropdown button", { hasText: item }).first().click();
}

/** Pick a tool from one of the ribbons. */
async function ribbon(page: Page, nav: string, tool: string): Promise<void> {
  await page.locator(`.main-nav [data-nav="${nav}"]`).click();
  await page.locator(".ribbon .tool", { hasText: tool }).first().click();
}

/** Coordination, arc flash and all studies sit on the Studies ribbon. */
async function openStudy(page: Page, mode: "tcc" | "arc" | "all"): Promise<void> {
  await page.locator('.main-nav [data-nav="studies"]').click();
  await page.locator(`.mode-tab[data-mode="${mode}"]`).click();
}

/** Open a step of the project tree so its equipment is listed. */
async function openStep(page: Page, label: string): Promise<void> {
  const step = page.locator(".step-row", { hasText: label });
  if ((await step.getAttribute("aria-expanded")) !== "true") await step.click();
}

/** Open "All studies", pick one, and run it. */
async function runStudyFromList(page: Page, id: string): Promise<void> {
  await openStudy(page, "all");
  await page.locator(`.study-row[data-study="${id}"]`).click();
  await page.locator(".primary-button").click();
}

async function nodeCount(page: Page): Promise<number> {
  return page.locator(".react-flow__node").count();
}

test("loads the sample grid and stays mounted", async ({ page }) => {
  await gotoApp(page);
  await expect(page.locator(".react-flow__node")).toHaveCount(8);
  await expect(page.locator(".right-panel")).toContainText("Select equipment");
});

test("adding a busbar keeps the UI alive (P0 regression)", async ({ page }) => {
  await gotoApp(page);
  const before = await nodeCount(page);
  await addBusbar(page);
  await expect(page.locator(".react-flow__node")).toHaveCount(before + 1);
  // The reported failure mode was a fully blank window.
  await expect(page.locator(".titlebar")).toBeVisible();
  await expect(page.locator(".statusbar")).toContainText("Unsaved changes");
});

test("select, drag, delete and undo an element (P0 regression)", async ({ page }) => {
  await gotoApp(page);
  const before = await nodeCount(page);
  await addBusbar(page);
  await expect(page.locator(".react-flow__node")).toHaveCount(before + 1);

  // Select the newly added (last) node from the canvas.
  const newNode = page.locator(".react-flow__node").last();
  const transformBefore = await newNode.getAttribute("style");
  await newNode.click();
  await expect(page.locator(".selected-card")).toBeVisible();

  // Drag it: the transform must change and persist.
  const box = await newNode.boundingBox();
  expect(box).not.toBeNull();
  await page.mouse.move(box!.x + box!.width / 2, box!.y + box!.height / 2);
  await page.mouse.down();
  await page.mouse.move(box!.x + box!.width / 2 + 160, box!.y + box!.height / 2 + 90, { steps: 12 });
  await page.mouse.up();
  await expect
    .poll(async () => newNode.getAttribute("style"))
    .not.toBe(transformBefore);

  // Delete, then undo restores it.
  await page.keyboard.press("Delete");
  await expect(page.locator(".react-flow__node")).toHaveCount(before);
  await page.keyboard.press("Control+z");
  await expect(page.locator(".react-flow__node")).toHaveCount(before + 1);
});

test("notes: add, edit inline, and keep the UI mounted", async ({ page }) => {
  await gotoApp(page);
  await ribbon(page, "annotations", "Add Note");
  await expect(page.locator(".annotation-node")).toHaveCount(1);
  await page.locator(".annotation-node").dblclick();
  const editor = page.locator(".annotation-node textarea");
  await expect(editor).toBeVisible();
  await editor.fill("Check cooler duty");
  await page.locator(".react-flow__pane").click({ position: { x: 30, y: 90 } });
  await expect(page.locator(".annotation-node")).toContainText("Check cooler duty");
  await expect(page.locator(".titlebar")).toBeVisible();
});

test("load flow runs to convergence and marks the document unsaved (P3 regression)", async ({ page }) => {
  await gotoApp(page);
  await page.locator(".primary-button").click();
  await expect(page.locator(".study-status")).toContainText("converged", { timeout: 60_000 });
  // Rounded human time ("123 ms" or "2.51 s"), never a raw float such as 149.32970000015445.
  await expect(page.locator(".study-status")).toHaveText(/ in (\d+ ms|\d+\.\d\d s)\./);
  await expect(page.locator(".statusbar")).toContainText("Unsaved changes");
});

test("example network opens from the Benchmarks ribbon (P1 regression path)", async ({ page }) => {
  await gotoApp(page);
  await ribbon(page, "benchmarks", "IEEE 9");
  await expect(page.locator(".view-tab.file")).toContainText("ieee9", { timeout: 30_000 });
  await expect(page.locator(".react-flow__node").first()).toBeVisible();
  // It arrives with every busbar on nearly the same spot, so it must be laid out.
  // Only nodes in view are mounted, so wait for the drawing to be framed.
  await expect(page.locator(".react-flow__node:has(.sld-bus)")).toHaveCount(9);
  const boxes = await page.locator(".react-flow__node:has(.sld-bus)").evaluateAll((nodes) => nodes.map((node) => { const { x, y } = node.getBoundingClientRect(); return [x, y]; }));
  expect(boxes).toHaveLength(9);
  const overlapping = boxes.filter(([x, y], i) => boxes.some(([u, v], j) => j !== i && Math.hypot(x - u, y - v) < 15));
  expect(overlapping).toEqual([]);
});

test("coordination: devices from breakers, too close, find settings, drag a curve, undo", async ({ page }) => {
  await gotoApp(page);
  await expect(page.locator(".solver-chip")).toContainText("Solver ready", { timeout: 60_000 });
  await openStudy(page, "tcc");
  await page.getByRole("button", { name: "Create from breakers" }).click();
  await expect(page.locator(".relay-row")).toHaveCount(2);
  await expect(page.locator(".tcc-curve")).toHaveCount(2);
  await expect(page.locator(".pair-row")).toContainText("Too close", { timeout: 60_000 });

  await page.getByRole("button", { name: "Find settings" }).click();
  await expect(page.locator(".pair-row")).toContainText("Selective");

  // Drag the upstream curve down: the margin must fail again, and one undo restores it.
  const at = await page.locator('[data-relay="relay-1"] .tcc-grab').evaluate((path: SVGPathElement) => {
    const point = path.getPointAtLength(path.getTotalLength() * 0.6);
    const box = path.ownerSVGElement!.getBoundingClientRect();
    return { x: box.left + point.x, y: box.top + point.y };
  });
  await page.mouse.move(at.x, at.y);
  await page.mouse.down();
  await page.mouse.move(at.x, at.y + 60, { steps: 8 });
  await page.mouse.up();
  await expect(page.locator(".pair-row")).toContainText("Too close");
  await page.keyboard.press("Control+z");
  await expect(page.locator(".pair-row")).toContainText("Selective");
});

test("coordination: add devices and a pair by hand", async ({ page }) => {
  await gotoApp(page);
  await openStudy(page, "tcc");
  await page.getByRole("button", { name: "Add device" }).click();
  const form = page.locator(".device-form");
  // Downstream (fast, sensitive) then upstream (slow, secure).
  await form.getByLabel(/Pickup/).fill("100");
  await form.getByLabel(/Time dial/).fill("0.2");
  await form.getByRole("button").click();
  await expect(page.locator(".relay-row")).toHaveCount(1);
  await form.getByLabel(/Pickup/).fill("200");
  await form.getByLabel(/Time dial/).fill("1");
  await form.getByRole("button").click();
  await expect(page.locator(".relay-row")).toHaveCount(2);
  await page.getByRole("button", { name: "Add pair" }).click();
  await page.locator(".pair-form").getByRole("button").click();
  await expect(page.locator(".pair-row")).toContainText("Selective", { timeout: 60_000 });
});

test("results stay visible but marked out of date after an edit, and F5 clears that", async ({ page }) => {
  await gotoApp(page);
  await page.locator(".primary-button").click();
  await expect(page.locator(".study-status")).toContainText("converged", { timeout: 60_000 });
  await openStep(page, "Loads & PV");
  await page.locator('.tree-row[data-id="load-main"]').click();
  const power = page.locator(".right-panel").getByLabel(/Active power/).first();
  await power.fill("0.9");
  await power.press("Enter");
  await expect(page.locator(".study-status")).toContainText("Out of date");
  await expect(page.locator(".canvas-wrap")).toHaveClass(/stale/);
  await power.fill("1.2");
  await power.press("F5"); // must solve with the value just typed
  await expect(page.locator(".study-status")).toContainText("converged", { timeout: 60_000 });
  await expect(page.locator(".canvas-wrap")).not.toHaveClass(/stale/);
  await expect(page.locator('.tree-row[data-id="load-main"]')).toContainText("1200 kW");
});

test("F5 in the data sheet saves the cell, then solves with it", async ({ page }) => {
  await gotoApp(page);
  await openStep(page, "Loads & PV");
  await page.locator('.view-tab[data-view="data"]').click();
  const cell = page.getByLabel("Active, MW, Factory Load");
  await cell.fill("0.5");
  await cell.press("F5");
  await expect(page.locator(".study-status")).toContainText("converged", { timeout: 60_000 });
  await expect(page.locator(".canvas-wrap")).not.toHaveClass(/stale/);
  await expect(page.locator('.tree-row[data-id="load-main"]')).toContainText("500 kW");
});

test("an answer that arrives after switching tabs is not shown in the other tab", async ({ page }) => {
  await gotoApp(page);
  await expect(page.locator(".solver-chip")).toContainText("Solver ready", { timeout: 60_000 });
  let release = () => {};
  const held = new Promise<void>((resolve) => { release = resolve; });
  await page.route("**/studies/load-flow", async (route) => { await held; await route.continue(); });
  await page.locator(".primary-button").click();
  await expect(page.locator(".study-status")).toContainText("Running");
  await menu(page, "File", "Copy into a new tab");
  const answered = page.waitForResponse("**/studies/load-flow");
  release();
  await answered;
  await expect(page.locator(".primary-button")).toBeEnabled();
  await expect(page.locator(".study-status")).toContainText("Not run yet");
});

test("a load is connected to the busbar that was clicked, and Escape cancels placing", async ({ page }) => {
  await gotoApp(page);
  await page.locator('.palette-item[data-kind="load"]').click();
  await expect(page.locator(".canvas-tag.tool")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.locator(".canvas-tag.tool")).toHaveCount(0);
  await page.locator('.palette-item[data-kind="load"]').click();
  await page.locator('.react-flow__node[data-id="bus-mcc"] .sld-hit').click();
  await expect(page.locator(".react-flow__node")).toHaveCount(9);
  await expect(page.locator(".right-panel").getByLabel(/Connected bus/)).toHaveValue("bus-mcc");
});

test("selection follows between drawing, list and table", async ({ page }) => {
  await gotoApp(page);
  await page.locator('.view-tab[data-view="lf"]').click();
  await expect(page.locator(".study-status")).toContainText("converged", { timeout: 60_000 });
  await page.locator('.page tr[data-id="tr-1"]').click();
  await page.getByRole("button", { name: "Back to diagram" }).click();
  await expect(page.locator('.tree-row.on[data-id="tr-1"]')).toBeVisible();
  await expect(page.locator(".selected-card")).toContainText("TR-1");
  await page.locator('.sld-switch[data-element="cb-mcc"]').click();
  await expect(page.locator(".selected-card")).toContainText("MCCB 630A");
});

test("auto-size cables: factory feeder passes all criteria", async ({ page }) => {
  await gotoApp(page);
  await runStudyFromList(page, "cable_sizing");
  await expect(page.locator(".cable-table-wrap")).toContainText("cbl-mcc", { timeout: 60_000 });
  await expect(page.locator(".cable-table-wrap")).toContainText("ok");
  await expect(page.locator(".titlebar")).toBeVisible();
});

test("BOM export: pick GBP, download XLSX workbook", async ({ page }) => {
  await gotoApp(page);
  await menu(page, "View", "Costing");
  await page.locator("#sec-outputs select").first().selectOption("GBP");
  const downloadPromise = page.waitForEvent("download");
  await page.locator("#sec-outputs button", { hasText: "BOM (XLSX)" }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toContain("gbp");
  expect(download.suggestedFilename()).toMatch(/\.xlsx$/);
});

test("arc flash study runs the IEEE 1584-2018 model", async ({ page }) => {
  await gotoApp(page);
  await openStudy(page, "arc");
  await page.locator(".primary-button").click();
  await expect(page.locator(".study-status")).toContainText("IEEE 1584-2018. Highest at", { timeout: 60_000 });
  await expect(page.locator(".arc-table")).toContainText("PPE category");
  await expect(page.locator(".arc-table tbody tr")).toHaveCount(3);

  const downloadPromise = page.waitForEvent("download");
  await page.locator(".dock button", { hasText: "NFPA 70E labels" }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe("voltengine-arc-flash-labels.pdf");
});

test("SLD export downloads SVG", async ({ page }) => {
  await gotoApp(page);
  const downloadPromise = page.waitForEvent("download");
  await ribbon(page, "reports", "SVG");
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe("voltengine-sld.svg");
});

test("theme toggle persists to dark mode", async ({ page }) => {
  await gotoApp(page);
  await page.locator(".settings-menu > summary").click();
  await page.locator(".settings-menu button", { hasText: "Dark theme" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  const stored = await page.evaluate(() => window.localStorage.getItem("voltengine-theme"));
  expect(stored).toBe("dark");
});

test("save/open round-trip: saved JSON reopens to the same node count", async ({ page }, testInfo) => {
  await gotoApp(page);
  await expect(page.locator(".react-flow__node")).toHaveCount(8);

  // Save downloads the grid JSON; capture it to a temp file.
  const downloadPromise = page.waitForEvent("download");
  await menu(page, "File", "Save");
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toMatch(/\.volt\.json$/);
  await expect(page.locator(".statusbar")).toContainText("Saved");
  const savedPath = testInfo.outputPath("roundtrip.volt.json");
  await download.saveAs(savedPath);

  // Mutate the canvas, then reopen the saved file: count must return to 8.
  await addBusbar(page);
  await expect(page.locator(".react-flow__node")).toHaveCount(9);
  await page.locator('input[type="file"][accept=".json,.volt.json"]').first().setInputFiles(savedPath);
  await expect(page.locator(".react-flow__node")).toHaveCount(8, { timeout: 30_000 });
  await expect(page.locator(".titlebar")).toBeVisible();
});

test("short-circuit study runs via F6 and reports converged", async ({ page }) => {
  await gotoApp(page);
  await page.keyboard.press("F6");
  await expect(page.locator(".study-status")).toContainText("Short circuit converged", { timeout: 60_000 });
  await expect(page.locator(".titlebar")).toBeVisible();
});

test("a generator placed in the app can run a short circuit, and its power factor can be edited", async ({ page }) => {
  await gotoApp(page);
  await page.locator(".tool-menu > summary", { hasText: "More" }).click();
  await page.locator('.tool-menu [data-kind="generator"]').click();
  await page.locator('.react-flow__node[data-id="bus-mcc"] .sld-hit').click();
  const factor = page.locator(".right-panel").getByLabel("Rated power factor");
  await expect(factor).toHaveValue("0.8");
  await expect(page.locator(".right-panel")).toContainText("typical starting values");
  await factor.fill("1.2");
  await factor.press("Enter");
  await expect(factor).toHaveValue("0.8"); // refused, so the field goes back
  await factor.fill("0.9");
  await factor.press("Enter");
  await expect(factor).toHaveValue("0.9");
  await expect(page.locator(".right-panel")).not.toContainText("typical starting values");
  await page.locator(".ribbon .tool", { hasText: "Short Circuit" }).click();
  await expect(page.locator(".study-status")).toContainText("Short circuit converged", { timeout: 60_000 });
});

test("an earth fault does not pass a breaker whose making duty was not checked", async ({ page }) => {
  await gotoApp(page);
  await page.locator('.main-nav [data-nav="sc"]').click();
  await page.locator(".ribbon button", { hasText: "Earth Fault" }).click();
  await page.keyboard.press("F6");
  await expect(page.locator(".study-status")).toContainText("Short circuit converged", { timeout: 60_000 });
  await expect(page.locator('.page tr[data-id="cb-mcc"]')).toContainText("making not checked");
  await page.getByRole("button", { name: "Back to diagram" }).click();
  await expect(page.locator(".canvas-wrap")).toContainText("% of Icu, not Icm");
  await page.locator('.sld-switch[data-element="cb-mcc"]').click();
  await expect(page.locator(".selected-card")).toContainText("Making not checked");
});

async function openTransformer(page: Page) {
  await page.locator('.react-flow__node[data-id="tr-1"] .sld-hit').dblclick();
  const editor = page.getByRole("dialog", { name: /TR-1/ });
  await expect(editor).toBeVisible();
  return editor;
}

test("transformer editor: a new tap position changes the load flow, as one undo step", async ({ page }) => {
  await gotoApp(page);
  const volts = page.locator('.tree-row[data-id="bus-04kv"] .v');
  await openStep(page, "Busbars");
  await page.locator(".primary-button").first().click();
  await expect(page.locator(".study-status")).toContainText("converged", { timeout: 60_000 });
  const before = Number(await volts.textContent());
  const editor = await openTransformer(page);
  await editor.getByRole("tab", { name: "Tap changer" }).click();
  await editor.getByLabel("Tap position").fill("9");
  await expect(editor.getByRole("button", { name: "Save changes" })).toBeDisabled();
  await editor.getByLabel("Tap position").fill("2");
  await expect(editor).toContainText("11.55 / 0.415");
  await editor.getByRole("button", { name: "Save changes" }).click();
  await expect(editor).toHaveCount(0);
  await expect(page.locator(".study-status")).toContainText("Out of date");
  await page.keyboard.press("F5");
  await expect(page.locator(".study-status")).toContainText("converged", { timeout: 60_000 });
  // Two steps of +2.5 % on the HV side lower the LV voltage by about 5 %.
  await expect.poll(async () => before - Number(await volts.textContent())).toBeGreaterThan(0.03);
  await page.keyboard.press("Control+z");
  await expect(page.locator(".right-panel").getByLabel("Tap position")).toHaveValue("0");
});

test("transformer editor: a catalogue type is previewed, applied and undone", async ({ page }) => {
  await gotoApp(page);
  await expect(page.locator(".solver-chip")).toContainText("Solver ready", { timeout: 60_000 });
  let editor = await openTransformer(page);
  await expect(editor).toContainText("Changed from catalogue", { timeout: 60_000 }); // the example has Uk 5 %, its type 6 %
  await editor.getByRole("button", { name: "Choose from catalogue" }).click();
  await expect(editor.getByRole("radio")).toHaveCount(14); // the 33 kV types do not fit
  await page.keyboard.press("Delete"); // must not reach the drawing
  await editor.getByRole("radio", { name: /1600 kVA/ }).check();
  await expect(editor).toContainText("Earth-fault data is not in the catalogue");
  await editor.getByRole("button", { name: "Use this type" }).click();
  await expect(editor.getByLabel("Rated power")).toHaveValue("1.6");
  await expect(editor).not.toContainText("Changed from catalogue");
  await editor.getByRole("button", { name: "Save changes" }).click();
  const rating = page.locator(".right-panel").getByLabel(/Rated power/);
  await expect(rating).toHaveValue("1.6");
  await page.keyboard.press("Control+z");
  await expect(rating).toHaveValue("1");
  editor = await openTransformer(page);
  await editor.getByLabel("Rated power").fill("7");
  await page.keyboard.press("Escape");
  await expect(editor).toHaveCount(0);
  await expect(rating).toHaveValue("1");
});

test("ANSI pack short-circuit shows the C37.010 duty view", async ({ page }) => {
  await gotoApp(page);
  await menu(page, "View", "Standards");
  await page.locator(".pack-row", { hasText: "pack-ansi-us" }).click();
  await page.getByRole("button", { name: "Close panel" }).click();
  await page.keyboard.press("F6");
  await expect(page.locator(".study-status")).toContainText("Short circuit converged", { timeout: 60_000 });
  await page.locator('.view-tab[data-view="sc"]').click();
  await expect(page.locator(".ansi-duty-wrap")).toContainText("ANSI C37.010 duty");
  await expect(page.locator(".ansi-duty-wrap table tbody tr").first()).toBeVisible();
  await expect(page.locator(".titlebar")).toBeVisible();
});

test("ANDES runtime panel shows status and install controls", async ({ page }) => {
  await gotoApp(page);
  await openStudy(page, "all");
  await page.locator('.study-row[data-study="dynamics_andes"]').click();
  const panel = page.locator(".andes-runtime-panel");
  await panel.scrollIntoViewIfNeeded();
  await expect(panel).toContainText("ANDES runtime");
  await expect(panel.getByRole("button", { name: "Refresh status" })).toBeVisible();
  await expect(panel.getByRole("button", { name: "Install ANDES runtime" })).toBeVisible();
  await expect(page.locator(".titlebar")).toBeVisible();
});

test("transient stability plots render for a dynamics run", async ({ page }) => {
  await gotoApp(page);
  await ribbon(page, "benchmarks", "IEEE 9");
  await expect(page.locator(".view-tab.file")).toContainText("ieee9", { timeout: 30_000 });
  await runStudyFromList(page, "run_dynamics");
  await expect(page.locator(".dyn-plots")).toBeVisible({ timeout: 60_000 });
  await expect(page.locator(".dyn-plot figcaption").first()).toContainText("Rotor angle");
  await expect(page.locator(".dyn-svg polyline").first()).toBeAttached();
  await expect(page.locator(".titlebar")).toBeVisible();
});

test("SLD PDF export downloads a PDF", async ({ page }) => {
  await gotoApp(page);
  const downloadPromise = page.waitForEvent("download");
  await ribbon(page, "reports", "PDF");
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe("voltengine-sld.pdf");
});

test("PSS/E RAW export downloads voltengine.raw", async ({ page }) => {
  await gotoApp(page);
  const downloadPromise = page.waitForEvent("download");
  await ribbon(page, "reports", "PSS/E RAW");
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe("voltengine.raw");
});

test("DOCX report export downloads voltengine-report.docx", async ({ page }) => {
  await gotoApp(page);
  const downloadPromise = page.waitForEvent("download");
  await ribbon(page, "reports", "Report DOCX");
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe("voltengine-report.docx");
});

test("pack rate editor enables Update rate once pack dir and item id are set", async ({ page }) => {
  await gotoApp(page);
  await menu(page, "View", "Costing");
  const outputs = page.locator("#sec-outputs");
  await outputs.getByLabel(/Pack dir/).fill("standards/packs/pack-iec-global");
  await outputs.getByLabel(/Rate item id/).fill("cable-240mm2");
  await expect(outputs.locator("button", { hasText: "Update rate" })).toBeEnabled();
});

test("new studies are listed and IEEE 519 / OpenDSS / ANDES run", async ({ page }) => {
  await gotoApp(page);
  await page.keyboard.press("F6");
  await expect(page.locator(".study-status")).toContainText("Short circuit converged", { timeout: 60_000 });
  await runStudyFromList(page, "ieee519");
  await expect(page.locator(".analysis-wrap")).toContainText("IEEE 519: PASS", { timeout: 60_000 });

  await runStudyFromList(page, "opendss_lf");
  await expect(page.locator(".analysis-wrap")).toContainText("OpenDSS unbalanced LF", { timeout: 60_000 });
  await expect(page.locator(".analysis-wrap")).toContainText("Losses");

  await runStudyFromList(page, "dynamics_andes");
  // The sample grid has no synchronous generators, so ANDES returns its
  // early-exit message deterministically instead of integrating a TDS.
  await expect(page.locator(".analysis-wrap")).toContainText("ANDES stability:", { timeout: 60_000 });
  await expect(page.locator(".titlebar")).toBeVisible();
});

test("every main tab opens its ribbon, and the Data view and back keep the drawing", async ({ page }) => {
  await gotoApp(page);
  for (const nav of ["home", "studies", "sc", "standards", "annotations", "reports", "benchmarks", "sld"]) {
    await page.locator(`.main-nav [data-nav="${nav}"]`).click();
    await expect(page.locator(`.main-nav [data-nav="${nav}"]`)).toHaveAttribute("aria-current", "page");
    expect(await page.locator(".ribbon .tool").count()).toBeGreaterThan(0);
  }
  await page.locator('.view-tab[data-view="lf"]').click();
  await expect(page.locator(".study-status")).toContainText("converged", { timeout: 60_000 });
  // From a study straight to the data sheet, then a ribbon tool must bring the drawing back.
  await page.locator('.view-tab[data-view="data"]').click();
  await expect(page.locator(".sheet-tabs")).toBeVisible();
  await expect(page.locator(".canvas-wrap")).toHaveCount(0);
  await page.locator('.palette-item[data-kind="load"]').click();
  await expect(page.locator(".canvas-tag.tool")).toBeVisible();
});

test("overview and bill of materials pages show the real model, and an edit updates the cost", async ({ page }) => {
  await gotoApp(page);
  await page.locator('.view-tab[data-view="overview"]').click();
  await expect(page.locator(".figure").first()).toContainText("3");
  await expect(page.locator(".page")).toContainText("11 kV Busbar, 0.4 kV Main Busbar, MCC-1");
  await expect(page.locator(".right-panel")).toHaveCount(0);

  await page.locator('.view-tab[data-view="bom"]').click();
  const total = page.locator(".bom-table tfoot td").last();
  await expect(total).toHaveText("66,540", { timeout: 60_000 });
  await expect(page.locator(".bom-table")).toContainText("Not priced");

  await page.locator('.view-tab[data-view="data"]').click();
  await page.locator(".sheet-tabs button", { hasText: "Cables and lines" }).click();
  const length = page.getByLabel(/^Length, km/).first();
  await length.fill("0.04");
  await length.press("Enter");
  await page.locator('.view-tab[data-view="bom"]').click();
  await expect(total).toHaveText("54,700", { timeout: 60_000 });

  // A study started from a page shows its results on the drawing.
  await page.keyboard.press("F6");
  await expect(page.locator(".study-status")).toContainText("Short circuit converged", { timeout: 60_000 });
  await expect(page.locator(".canvas-wrap")).toBeVisible();
});

test("study pages follow the selected bus and lead back to the results on the diagram", async ({ page }) => {
  await gotoApp(page);
  await page.locator('.view-tab[data-view="lf"]').click();
  await expect(page.locator(".study-status")).toContainText("converged", { timeout: 60_000 });
  await page.locator('.page tr[data-id="bus-mcc"]').click();
  await expect(page.locator(".figure").first()).toContainText("MCC-1");
  await expect(page.locator(".figure").nth(2)).toContainText("Normal");
  await page.getByRole("button", { name: "Back to diagram" }).click();
  await expect(page.locator(".canvas-wrap .sld-value").first()).toBeVisible();
  await page.getByRole("button", { name: /Back to editing/ }).click();
  await expect(page.locator(".canvas-wrap .sld-value")).toHaveCount(0);
});

test("Pan stops equipment from being dragged", async ({ page }) => {
  await gotoApp(page);
  await ribbon(page, "sld", "Pan");
  const node = page.locator('.react-flow__node[data-id="load-main"]');
  const before = await node.getAttribute("style");
  const box = (await node.boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width / 2 + 80, box.y + box.height / 2 + 40, { steps: 8 });
  await page.mouse.up();
  expect(await node.getAttribute("style")).toBe(before);
  await expect(page.locator(".statusbar")).toContainText("Saved");
});

// ============================================================================
// Task 1 — per-study E2E sweep (H4 remainder)
// ============================================================================

test("advanced studies sweep", async ({ page }) => {
  await gotoApp(page);

  // Studies already covered in other tests (do not duplicate):
  // - "IEEE 519 check" (ieee519)
  // - "OpenDSS unbalanced LF" (opendss_lf)
  // - "ANDES stability" (dynamics_andes)
  // - "Auto-size cables" (cable_sizing)
  // - "Arc flash" (arc_flash)
  // Excluded as too slow on sample grid:
  // - "DER/BESS dispatch (8760 h)" (pypsa_der)
  // - "PV hosting capacity" (hosting_capacity)

  const studiesToRun = [
    { label: "Model check", id: "check_model" },
    { label: "Contingency N-1", id: "run_contingency" },
    { label: "Time series", id: "run_time_series" },
    { label: "OPF dispatch", id: "run_opf" },
    { label: "DC load flow", id: "dc_load_flow" },
    { label: "Flow sensitivities (PTDF)", id: "flow_sensitivities" },
    { label: "Voltage sensitivities", id: "voltage_sensitivities" },
    { label: "PV curve", id: "pv_curve" },
    { label: "QV curve", id: "qv_curve" },
    { label: "Dynamics", id: "run_dynamics" },
    { label: "Harmonic scan", id: "harmonic_scan" },
    { label: "Motor starting", id: "motor_starting" },
    { label: "Area summary", id: "areas" },
    { label: "Breaker duty", id: "breaker_duty" },
    { label: "Line constants", id: "line_constants" },
  ];

  const excludedStudies = [
    { label: "DER/BESS dispatch (8760 h)", id: "pypsa_der", reason: "8760-hour solve too slow for E2E gate" },
    { label: "PV hosting capacity", id: "hosting_capacity", reason: "12 bisection solves too slow for E2E gate" },
  ];

  // Excluded studies must still be listed.
  await openStudy(page, "all");
  for (const study of excludedStudies) {
    await expect(page.locator(`.study-row[data-study="${study.id}"]`)).toContainText(study.label);
  }

  for (const study of studiesToRun) {
    await runStudyFromList(page, study.id);
    // The heading names the study whose result is on screen, so a stale result cannot pass.
    await expect(page.locator(".analysis-head b")).toHaveText(study.label, { timeout: 90_000 });
    await expect(page.locator(".study-status .critical"), `error shown for ${study.label}`).toHaveCount(0);
    console.log(`[SWEEP] ${study.label} (${study.id})`);
  }
  await page.locator('.drawer-tabs button[data-tab="Log"]').click();
  await expect(page.locator(".console-line.error")).toHaveCount(0);

  // Final sanity: app still alive
  await expect(page.locator(".titlebar")).toBeVisible();
});

test("Dashboard button opens compliance dashboard with PASS/WARNING/FAIL counts", async ({ page }) => {
  await gotoApp(page);

  // Click Dashboard in Outputs section (does NOT trigger a download; only populates Studies tab)
  await menu(page, "View", "Costing");
  await page.locator("#sec-outputs button", { hasText: "Dashboard" }).click();

  // Verify Studies tab shows "Compliance dashboard" title
  await expect(page.locator(".analysis-head b")).toContainText("Compliance dashboard", { timeout: 30_000 });

  // Verify summary mentions PASS/WARNING/FAIL counts line
  const summaryText = await page.locator(".analysis-summary").textContent();
  expect(summaryText).toMatch(/pass|PASS/);
  expect(summaryText).toMatch(/fail|FAIL/);
  expect(summaryText).toMatch(/warning|WARNING/);
  console.log(`[DASHBOARD] Summary: ${summaryText}`);
});

test("Compliance report HTML export downloads compliance-report.html", async ({ page }) => {
  await gotoApp(page);

  const downloadPromise = page.waitForEvent("download");
  await menu(page, "View", "Costing");
  await page.locator("#sec-outputs button", { hasText: "Report (HTML)" }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe("compliance-report.html");
  await expect(page.locator(".titlebar")).toBeVisible();
});

// ============================================================================
// Task 2 — C7 large-canvas measurement
// ============================================================================

test("C7 large-canvas measurement: 1000-bus radial grid load & render performance", async ({ page }) => {
  test.setTimeout(240_000);

  // Generate 1000-bus radial grid JSON in Node (temp file)
  const gridJson = generate1000BusGrid();
  const fs = await import("node:fs");
  const os = await import("node:os");
  const path = await import("node:path");
  const tmpPath = path.join(os.tmpdir(), `voltgrid-1000bus-${Date.now()}.volt.json`);
  fs.writeFileSync(tmpPath, JSON.stringify(gridJson));

  try {
    await page.goto("/");
    await expect(page.locator(".titlebar")).toBeVisible();

    // Measure (a) ms from file set to first .react-flow__node attached
    const t0 = Date.now();
    await page.locator('input[type="file"][accept=".json,.volt.json"]').first().setInputFiles(tmpPath);

    // Wait for first node to appear
    await expect
      .poll(() => page.locator(".react-flow__node").count(), { timeout: 60_000 })
      .toBeGreaterThan(0);
    const tFirstNode = Date.now();
    const firstNodeMs = tFirstNode - t0;

    // Measure (b) ms until node count stable (>0) and canvas viewport visible
    let prevCount = 0;
    let stableCount = 0;
    let tStable = 0;
    for (let i = 0; i < 30; i++) {
      const count = await page.locator(".react-flow__node").count();
      if (count > 0 && count === prevCount) {
        stableCount++;
        if (stableCount >= 3) {
          tStable = Date.now();
          break;
        }
      } else {
        stableCount = 0;
        prevCount = count;
      }
      await page.waitForTimeout(200);
    }
    const stableMs = tStable ? tStable - t0 : 0;

    // Also check canvas viewport visible
    await expect(page.locator(".react-flow__viewport")).toBeVisible({ timeout: 10_000 });

    // Measure (c) average rAF frame time + fps over 3 s idle after load
    const perfMetrics = await page.evaluate(async () => {
      const samples: number[] = [];
      let frame = 0;
      let lastTime = performance.now();
      let resolveFn: (value: { avgFrameMs: number; fps: number }) => void;
      const promise = new Promise<{ avgFrameMs: number; fps: number }>((resolve) => {
        resolveFn = resolve;
      });

      function tick(now: number) {
        const dt = now - lastTime;
        samples.push(dt);
        lastTime = now;
        frame++;
        if (now - performance.timeOrigin > 3000 || samples.length >= 180) {
          const avg = samples.reduce((a, b) => a + b, 0) / samples.length;
          resolveFn({ avgFrameMs: avg, fps: 1000 / avg });
        } else {
          requestAnimationFrame(tick);
        }
      }
      requestAnimationFrame(tick);
      return promise;
    });

    // Measure (d) count of rendered .react-flow__node elements (onlyRenderVisibleElements culls)
    const renderedNodeCount = await page.locator(".react-flow__node").count();

    // Assertions: generous anti-flake bounds
    expect(firstNodeMs, "first node attached").toBeLessThan(60_000);
    expect(perfMetrics.fps, "average fps over 3s idle").toBeGreaterThan(5);
    expect(renderedNodeCount, "rendered node count").toBeGreaterThan(0);

    // Log all numbers with prefix "C7-PERF"
    console.log(`C7-PERF firstNodeMs=${firstNodeMs}`);
    console.log(`C7-PERF stableMs=${stableMs}`);
    console.log(`C7-PERF avgFrameMs=${perfMetrics.avgFrameMs.toFixed(2)}`);
    console.log(`C7-PERF fps=${perfMetrics.fps.toFixed(2)}`);
    console.log(`C7-PERF renderedNodeCount=${renderedNodeCount}`);
  } finally {
    // Cleanup temp file
    fs.unlinkSync(tmpPath);
  }
});

function generate1000BusGrid(): object {
  const buses = [];
  const lines = [];
  const loads = [];
  const extGrids = [];

  for (let i = 1; i <= 1000; i++) {
    const id = `bus-${String(i).padStart(4, "0")}`;
    buses.push({
      id,
      name: id,
      vn_kv: 11.0,
      type: "pq",
      in_service: true,
      x: i * 50,
      y: 0,
    });
  }

  // External grid at bus-0001
  extGrids.push({
    id: "ext-grid-1",
    bus: "bus-0001",
    vm_pu: 1.0,
    va_deg: 0.0,
    s_sc_max_mva: 1000,
    s_sc_min_mva: 500,
    rx_max: 0.1,
    rx_min: 0.1,
    in_service: true,
  });

  // Lines between consecutive buses
  for (let i = 1; i < 1000; i++) {
    const from = `bus-${String(i).padStart(4, "0")}`;
    const to = `bus-${String(i + 1).padStart(4, "0")}`;
    lines.push({
      id: `line-${String(i).padStart(4, "0")}`,
      name: `line-${String(i).padStart(4, "0")}`,
      from_bus: from,
      to_bus: to,
      r_ohm_per_km: 0.1,
      x_ohm_per_km: 0.08,
      c_nf_per_km: 0,
      length_km: 1.0,
      max_i_ka: 0.2,
      in_service: true,
      std_type: "NAYY 4x150 SE",
    });
  }

  // Loads 0.05 MW at every 10th bus (starting from bus-0010)
  for (let i = 10; i <= 1000; i += 10) {
    const busId = `bus-${String(i).padStart(4, "0")}`;
    loads.push({
      id: `load-${String(i / 10).padStart(3, "0")}`,
      name: `load-${String(i / 10).padStart(3, "0")}`,
      bus: busId,
      p_mw: 0.05,
      q_mvar: 0.02,
      scaling: 1.0,
      in_service: true,
    });
  }

  return {
    id: "grid-1000bus",
    name: "1000-bus radial test grid",
    version: "1.0",
    standards_pack: { id: "pack-iec-global", version: "1.0" },
    buses,
    lines,
    loads,
    ext_grids: extGrids,
    transformers: [],
    switches: [],
    capacitors: [],
    generators: [],
    motors: [],
    dlines: [],
    measurements: [],
    annotations: [],
    studies: {},
    results: {},
  };
}

import { expect, test, type Page } from "@playwright/test";

const EMPTY_GRID = {
  schema_version: "1.2",
  id: "empty-test",
  name: "Arrangements test",
  frequency_hz: 50,
  buses: [],
};

async function loadEmptyNetwork(page: Page, testInfo: { outputPath: (name: string) => string }) {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");
  await expect(page.locator(".titlebar")).toBeVisible();
  const emptyPath = testInfo.outputPath("empty.volt.json");
  const fs = await import("node:fs");
  fs.writeFileSync(emptyPath, JSON.stringify(EMPTY_GRID), "utf8");
  await page.locator('input[type="file"][accept=".json,.volt.json"]').first().setInputFiles(emptyPath);
  await expect(page.locator(".project-head")).toContainText("Arrangements test");
  await expect(page.locator(".react-flow__node")).toHaveCount(0);
  return errors;
}

async function openArrangementDialog(page: Page) {
  await page.locator("[data-nav=sld]").click();
  await page.getByRole("button", { name: "Arrangement", exact: true }).click();
  const dialog = page.getByRole("dialog", { name: "Place a busbar arrangement" });
  await expect(dialog).toBeVisible();
  return dialog;
}

async function clickNode(page: Page, id: string) {
  const node = page.locator(`.react-flow__node[data-id="${id}"]`);
  await expect(node).toBeVisible();
  const hit = node.locator(".sld-hit").first();
  const box = (await hit.boundingBox()) ?? (await node.boundingBox())!;
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
}

test("place all four arrangements, connect equipment, run studies, undo in one step, and verify UI rules", async ({ page }, testInfo) => {
  const errors = await loadEmptyNetwork(page, testInfo);
  await expect(page.locator(".solver-chip")).toContainText("Solver ready", { timeout: 60_000 });

  // 1. Place Single busbar (with keyboard Enter -> Enter at center)
  {
    const dialog = await openArrangementDialog(page);
    await expect(dialog).toContainText("1 busbar, 4 connection points, 4 breakers");
    await dialog.getByLabel("Name prefix").fill("SingleOne");
    await dialog.getByLabel("Voltage").fill("11");
    await dialog.getByLabel("Bays", { exact: true }).fill("3");
    await dialog.getByRole("button", { name: "Place" }).press("Enter");
    await expect(page.locator(".canvas-tag.tool")).toContainText("Click where the arrangement should go. Esc to cancel.");
    await expect.poll(() => page.evaluate(() => document.activeElement?.classList.contains("canvas-wrap"))).toBe(true);
    await page.keyboard.press("Enter");
    await expect(page.locator(".canvas-tag.tool")).toHaveCount(0);
    await expect(page.locator(".react-flow__node")).toHaveCount(4); // 1 bar + 3 bays
    const zoom = await page.locator(".react-flow__viewport").evaluate((element) => {
      const transform = getComputedStyle(element).transform;
      return transform === "none" ? 1 : new DOMMatrixReadOnly(transform).a;
    });
    expect(zoom).toBeLessThanOrEqual(1);
  }

  // Undo in one step removes the entire arrangement
  await page.keyboard.press("Control+z");
  await expect(page.locator(".react-flow__node")).toHaveCount(0);

  // Redo restores it, or place fresh Single + Double + B&H + Ring
  await page.keyboard.press("Control+y");
  await expect(page.locator(".react-flow__node")).toHaveCount(4);

  // 2. Place Double busbar via Ctrl+K command
  {
    await page.keyboard.press("Control+k");
    const cmd = page.getByRole("combobox", { name: "Search equipment and commands" });
    await cmd.fill("Place a busbar arrangement");
    await page.keyboard.press("Enter");
    const dialog = page.getByRole("dialog", { name: "Place a busbar arrangement" });
    await expect(dialog).toBeVisible();
    await dialog.getByRole("radio", { name: /Double busbar/ }).check();
    await dialog.getByLabel("Name prefix").fill("DoubleOne");
    await dialog.getByLabel("Voltage").fill("33");
    await dialog.getByLabel("Bays", { exact: true }).fill("2");
    await dialog.getByRole("checkbox", { name: /Disconnectors on both sides/ }).check();
    await expect(dialog).toContainText("2 busbars, 8 connection points, 3 breakers, 8 disconnectors");
    await dialog.getByRole("button", { name: "Place" }).click();
    const pane = (await page.locator(".react-flow__pane").boundingBox())!;
    await page.mouse.click(pane.x + pane.width * 0.75, pane.y + pane.height * 0.35);
    await expect(page.locator(".react-flow__node")).toHaveCount(14); // 4 + (2 + 8)
  }

  // 3. Place Breaker and a half
  {
    const dialog = await openArrangementDialog(page);
    await dialog.getByRole("radio", { name: /Breaker and a half/ }).check();
    await dialog.getByLabel("Name prefix").fill("BahOne");
    await dialog.getByLabel("Voltage").fill("132");
    await dialog.getByLabel("Diameters").fill("1");
    await dialog.getByRole("checkbox", { name: /Disconnectors on both sides/ }).uncheck();
    await expect(dialog).toContainText("2 busbars, 2 connection points, 3 breakers");
    await dialog.getByRole("button", { name: "Place" }).click();
    const pane = (await page.locator(".react-flow__pane").boundingBox())!;
    await page.mouse.click(pane.x + pane.width * 0.25, pane.y + pane.height * 0.75);
    await expect(page.locator(".react-flow__node")).toHaveCount(18); // 14 + 4
  }

  // 4. Place Ring
  {
    const dialog = await openArrangementDialog(page);
    await dialog.getByRole("radio", { name: /^Ring/ }).check();
    await dialog.getByLabel("Name prefix").fill("RingOne");
    await dialog.getByLabel("Voltage").fill("110");
    await dialog.getByLabel("Circuits", { exact: true }).fill("4");
    await expect(dialog).toContainText("4 connection points, 4 breakers");
    await dialog.getByRole("button", { name: "Place" }).click();
    const pane = (await page.locator(".react-flow__pane").boundingBox())!;
    await page.mouse.click(pane.x + pane.width * 0.75, pane.y + pane.height * 0.75);
    await expect(page.locator(".react-flow__node")).toHaveCount(22); // 18 + 4
  }

  // Verify Inspector shows "Connection point" on a bay node and "Connected here" lists bus switches
  const singleBay1 = await page.locator(".react-flow__node-bus").filter({ hasText: "SingleOne Bay 1" }).getAttribute("data-id");
  const singleBay2 = await page.locator(".react-flow__node-bus").filter({ hasText: "SingleOne Bay 2" }).getAttribute("data-id");
  const doubleBay1 = await page.locator(".react-flow__node-bus").filter({ hasText: "DoubleOne Bay 1" }).getAttribute("data-id");
  expect(singleBay1 && singleBay2 && doubleBay1).toBeTruthy();

  await clickNode(page, singleBay1!);
  await expect(page.locator(".right-panel")).toContainText("Connection point");
  await expect(page.locator(".right-panel")).toContainText("SingleOne CB 1");

  // Breaker tool clicked on a coupler gives "This is a bus switch already."
  await page.locator("[data-nav=sld]").click();
  await page.getByRole("button", { name: "Breaker", exact: true }).click();
  await page.locator(".sld-switch").first().click({ force: true });
  await expect(page.locator(".notice")).toContainText("This is a bus switch already.");

  // Disconnector cannot be turned into a breaker via catalogue
  const dsId = await page.locator(".sld-switch").filter({ hasText: "DoubleOne DS 1.1" }).getAttribute("data-element");
  expect(dsId).toBeTruthy();
  await page.locator(`.sld-switch[data-element="${dsId}"]`).click({ force: true });
  await page.getByRole("button", { name: "Open editor" }).click();
  const swEditor = page.getByRole("dialog");
  await swEditor.getByRole("button", { name: "Choose from catalogue" }).click();
  await swEditor.getByRole("checkbox", { name: /Only types that fit/ }).uncheck();
  await swEditor.getByRole("radio").first().check();
  await expect(swEditor).toContainText(/Disconnectors cannot use a breaker type/i);
  await expect(swEditor.getByRole("button", { name: "Use this type" })).toBeDisabled();
  await page.keyboard.press("Escape");
  await page.keyboard.press("Escape");

  // Connect Grid infeed, Load, Transformer, and Cable to bays by clicking
  await page.locator(".tool-menu > summary", { hasText: "More" }).click();
  await page.locator('[data-kind="external_grid"]').first().click();
  await clickNode(page, doubleBay1!);

  await page.getByRole("button", { name: "Load", exact: true }).click();
  await clickNode(page, singleBay2!);

  await page.getByRole("button", { name: "Transformer", exact: true }).click();
  await clickNode(page, doubleBay1!);
  await clickNode(page, singleBay1!);

  await page.getByRole("button", { name: "Feeder", exact: true }).click();
  await clickNode(page, singleBay1!);
  await clickNode(page, singleBay2!);

  // Run load flow and short circuit
  await page.keyboard.press("F5");
  await expect(page.locator(".study-status").first()).toContainText("converged", { timeout: 60_000 });
  await page.keyboard.press("F6");
  await expect(page.locator(".study-status").first()).toContainText("converged", { timeout: 60_000 });

  expect(errors).toEqual([]);
});

test("Part E acceptance: 33 kV double and 11 kV single substations joined by transformer and cable, edited, saved, and reopened", async ({ page }, testInfo) => {
  const errors = await loadEmptyNetwork(page, testInfo);
  await expect(page.locator(".solver-chip")).toContainText("Solver ready", { timeout: 60_000 });

  // Place 33 kV double busbar as substation "Sub33"
  {
    const dialog = await openArrangementDialog(page);
    await dialog.getByRole("radio", { name: /Double busbar/ }).check();
    await dialog.getByLabel("Name prefix").fill("Sub33");
    await dialog.getByLabel("Voltage").fill("33");
    await dialog.getByLabel("Bays", { exact: true }).fill("2");
    await dialog.getByRole("checkbox", { name: /Disconnectors on both sides/ }).uncheck();
    await dialog.getByRole("checkbox", { name: "Make it a substation" }).check();
    await dialog.getByLabel("Rated current").fill("1250");
    await dialog.getByLabel("Breaking (Icu)").fill("31.5");
    await dialog.getByLabel("Making (Icm)").fill("78.75");
    await dialog.getByRole("button", { name: "Place" }).click();
    const pane = (await page.locator(".react-flow__pane").boundingBox())!;
    await page.mouse.click(pane.x + pane.width * 0.3, pane.y + pane.height * 0.3);
  }

  // Place 11 kV single busbar as substation "Sub11"
  {
    const dialog = await openArrangementDialog(page);
    await dialog.getByRole("radio", { name: /Single busbar/ }).check();
    await dialog.getByLabel("Name prefix").fill("Sub11");
    await dialog.getByLabel("Voltage").fill("11");
    await dialog.getByLabel("Bays", { exact: true }).fill("3");
    await dialog.getByRole("checkbox", { name: "Make it a substation" }).check();
    await dialog.getByLabel("Rated current").fill("630");
    await dialog.getByLabel("Breaking (Icu)").fill("25");
    await dialog.getByLabel("Making (Icm)").fill("62.5");
    await dialog.getByRole("button", { name: "Place" }).click();
    const pane = (await page.locator(".react-flow__pane").boundingBox())!;
    await page.mouse.click(pane.x + pane.width * 0.7, pane.y + pane.height * 0.65);
  }

  // Verify Substations tab shows both blocks
  await page.getByRole("tab", { name: "Substations" }).click();
  await expect(page.locator(".substation-block")).toHaveCount(2);

  // Disabled notice on Substations tab
  await page.locator("[data-nav=sld]").click();
  await page.getByRole("button", { name: "Arrangement", exact: true }).click();
  await expect(page.locator(".notice")).toContainText("Open a substation or the whole network to add equipment.");

  // Switch back to Whole network, add Grid on Sub33 Bay 1, Load on Sub11 Bay 2, Transformer & Cable between Sub33 and Sub11
  await page.getByRole("tab", { name: "Whole network" }).click();
  const sub33Bay1 = (await page.locator(".react-flow__node-bus").filter({ hasText: "Sub33 Bay 1" }).getAttribute("data-id"))!;
  const sub33Bay2 = (await page.locator(".react-flow__node-bus").filter({ hasText: "Sub33 Bay 2" }).getAttribute("data-id"))!;
  const sub11Bay1 = (await page.locator(".react-flow__node-bus").filter({ hasText: "Sub11 Bay 1" }).getAttribute("data-id"))!;
  const sub11Bay2 = (await page.locator(".react-flow__node-bus").filter({ hasText: "Sub11 Bay 2" }).getAttribute("data-id"))!;
  const sub11Bay3 = (await page.locator(".react-flow__node-bus").filter({ hasText: "Sub11 Bay 3" }).getAttribute("data-id"))!;

  await page.locator(".tool-menu > summary", { hasText: "More" }).click();
  await page.locator('[data-kind="external_grid"]').first().click();
  await clickNode(page, sub33Bay1);

  await page.getByRole("button", { name: "Load", exact: true }).click();
  await clickNode(page, sub11Bay2);

  await page.getByRole("button", { name: "Transformer", exact: true }).click();
  await clickNode(page, sub33Bay2);
  await clickNode(page, sub11Bay1);

  await page.getByRole("button", { name: "Feeder", exact: true }).click();
  await clickNode(page, sub11Bay1);
  await clickNode(page, sub11Bay3);

  // Edit a rating on Whole network (Sub33 CB 1)
  await page.locator(".sld-switch").filter({ hasText: "Sub33 CB 1" }).click({ force: true });
  await page.locator(".right-panel").getByLabel("Rated current").fill("1600");
  await page.locator(".right-panel").getByLabel("Rated current").press("Enter");

  // Open both substation diagrams, edit a rating and a position on each
  await page.getByRole("tab", { name: "Substations" }).click();
  await page.locator(".substation-block").filter({ hasText: "Sub33" }).dblclick();
  await expect(page.getByRole("tab", { name: "Sub33" })).toHaveAttribute("aria-selected", "true");
  await page.locator(".sld-switch").filter({ hasText: "Sub33 CB 2" }).click({ force: true });
  await page.locator(".right-panel").getByLabel("Breaking rating").fill("40");
  await page.locator(".right-panel").getByLabel("Breaking rating").press("Enter");

  const sub33Node = page.locator(`.react-flow__node[data-id="${sub33Bay1}"]`);
  const b33 = (await sub33Node.boundingBox())!;
  await page.mouse.move(b33.x + b33.width / 2, b33.y + b33.height / 2);
  await page.mouse.down();
  await page.mouse.move(b33.x + b33.width / 2 + 40, b33.y + b33.height / 2 + 20, { steps: 4 });
  await page.mouse.up();

  await page.getByRole("tab", { name: "Substations" }).click();
  await page.locator(".substation-block").filter({ hasText: "Sub11" }).dblclick();
  await expect(page.getByRole("tab", { name: "Sub11" })).toHaveAttribute("aria-selected", "true");
  await page.locator(".sld-switch").filter({ hasText: "Sub11 CB 1" }).click({ force: true });
  await page.locator(".right-panel").getByLabel("Rated current").fill("800");
  await page.locator(".right-panel").getByLabel("Rated current").press("Enter");

  const sub11Node = page.locator(`.react-flow__node[data-id="${sub11Bay2}"]`);
  const b11 = (await sub11Node.boundingBox())!;
  await page.mouse.move(b11.x + b11.width / 2, b11.y + b11.height / 2);
  await page.mouse.down();
  await page.mouse.move(b11.x + b11.width / 2 + 30, b11.y + b11.height / 2 + 20, { steps: 4 });
  await page.mouse.up();

  // Run load flow & short circuit before saving
  await page.getByRole("tab", { name: "Whole network" }).click();
  await page.keyboard.press("F5");
  await expect(page.locator(".study-status").first()).toContainText("converged", { timeout: 60_000 });
  const lfSummaryBefore = await page.locator(".study-status").first().innerText();

  // Save file
  const downloadPromise = page.waitForEvent("download");
  await page.locator(".app-menu > summary", { hasText: "File" }).click();
  await page.locator(".app-menu[open] .menu-dropdown button", { hasText: "Save" }).first().click();
  const download = await downloadPromise;
  const savedPath = testInfo.outputPath("part-e.volt.json");
  await download.saveAs(savedPath);

  const fs = await import("node:fs");
  const savedJson = JSON.parse(fs.readFileSync(savedPath, "utf8"));
  expect(savedJson.substations).toHaveLength(2);
  expect(savedJson.diagrams).toHaveLength(2);

  // Switch to IEEE 9, then reopen saved file and verify equality
  await page.getByRole("button", { name: "Benchmarks" }).or(page.locator("[data-nav=benchmarks]")).first().click();
  await page.getByRole("button", { name: "IEEE 9" }).click();
  await expect(page.locator(".project-head")).toContainText(/ieee9/i, { timeout: 30_000 });

  await page.locator('input[type="file"][accept=".json,.volt.json"]').first().setInputFiles(savedPath);
  await expect(page.locator(".project-head")).toContainText("Arrangements test", { timeout: 30_000 });

  // Download again and compare model structure (ids, positions, switches, diagrams, substations)
  const downloadPromise2 = page.waitForEvent("download");
  await page.locator(".app-menu > summary", { hasText: "File" }).click();
  await page.locator(".app-menu[open] .menu-dropdown button", { hasText: "Save" }).first().click();
  const download2 = await downloadPromise2;
  const reopenedPath = testInfo.outputPath("part-e-reopened.volt.json");
  await download2.saveAs(reopenedPath);
  const reopenedJson = JSON.parse(fs.readFileSync(reopenedPath, "utf8"));

  expect(reopenedJson.buses).toEqual(savedJson.buses);
  expect(reopenedJson.switches).toEqual(savedJson.switches);
  expect(reopenedJson.diagrams).toEqual(savedJson.diagrams);
  expect(reopenedJson.substations).toEqual(savedJson.substations);

  // Re-run load flow on reopened model and compare summary
  await page.keyboard.press("F5");
  await expect(page.locator(".study-status").first()).toContainText("converged", { timeout: 60_000 });
  await expect(page.locator(".study-status").first()).toContainText("Everything is within limits");
  expect(lfSummaryBefore).toContain("Everything is within limits");

  expect(errors).toEqual([]);
});

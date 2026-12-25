import { expect, test } from "@playwright/test";

test("substations overview, navigation, status, undo, ungroup, and save round trip", async ({ page }, testInfo) => {
  await page.goto("/");

  // Load the Industrial plant example
  await page.getByRole("button", { name: "Benchmarks" }).or(page.locator("[data-nav=benchmarks]")).first().click();
  await page.getByRole("button", { name: "Industrial plant" }).click();
  await expect(page.locator(".project-head")).toContainText(/industrial plant/i);
  await expect.poll(() => page.locator(".react-flow__node").count()).toBeGreaterThan(15);

  // Select a busbar on Whole network, switch to empty Substations tab, Delete refuses and keeps the busbar (113)
  await page.locator('.react-flow__node[data-id="G1_33"]').click();
  await page.getByRole("tab", { name: "Substations" }).click();
  await expect(page.getByRole("tab", { name: "Substations" })).toHaveAttribute("aria-selected", "true");
  await expect(page.locator(".substation-empty")).toBeVisible();
  await expect(page.locator(".react-flow__node")).toHaveCount(0);
  await expect(page.locator(".sld-wire")).toHaveCount(0);
  await expect(page.locator(".react-flow__minimap")).toHaveCount(0);
  await expect(page.locator(".canvas-foot")).toHaveCount(0);
  await expect(page.locator(".canvas-zoom")).toHaveCount(0);
  await page.keyboard.press("Delete");
  await expect(page.locator(".notice")).toContainText("is not shown on this view");

  // Opening Add substations and pressing Escape restores focus to the empty-state button (item 26)
  await page.locator(".substation-empty").getByRole("button", { name: "Add substations" }).click();
  await expect(page.getByRole("dialog", { name: "Add substations" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.locator(".substation-empty").getByRole("button", { name: "Add substations" })).toBeFocused();

  // New diagram dialog on overview labels the copy choice as "A copy of the whole network" and Ctrl+Z undoes typing (items 23, 30)
  await page.getByRole("button", { name: "New diagram" }).click();
  const newDiagDialog = page.getByRole("dialog", { name: "New diagram" });
  await expect(newDiagDialog).toContainText("A copy of the whole network");
  const diagNameInput = newDiagDialog.getByLabel("Name");
  await diagNameInput.fill("Temp name");
  await page.keyboard.press("Control+z");
  await expect(diagNameInput).not.toHaveValue("Temp name");
  await page.keyboard.press("Escape");

  // Add substations from area names with one area (SUB10) unticked -> 13 solid blocks + 1 dashed ungrouped block
  await page.locator(".substation-empty").getByRole("button", { name: "Add substations" }).click();
  const addDialog = page.getByRole("dialog", { name: "Add substations" });
  await expect(addDialog).toBeVisible();
  await expect(addDialog).toContainText("54 busbars will be included");
  await addDialog.locator(".diagram-check-row", { hasText: "SUB10" }).locator('input[type="checkbox"]').uncheck();
  await expect(addDialog).toContainText("50 busbars will be included");
  await addDialog.getByRole("button", { name: "Create" }).click();

  await expect(page.locator(".substation-block")).toHaveCount(14);
  const dashedBlock = page.locator(".substation-block.ungrouped");
  await expect(dashedBlock).toHaveCount(1);
  await expect(dashedBlock).toContainText("Not grouped");
  await expect(dashedBlock).toContainText("11 / 0.4 kV, 4 busbars");
  await expect(page.locator(".canvas-legend")).toContainText("Substations: 13");
  await expect(page.locator(".canvas-legend")).toContainText("Not grouped: 4 busbars");

  // Select dashed block -> Inspector shows "Show in whole network" and "Make a substation"
  await dashedBlock.click();
  await expect(page.locator(".right-panel")).toContainText("Not grouped");
  await expect(page.locator(".right-panel").getByRole("button", { name: "Show in whole network" })).toBeVisible();
  await page.locator(".right-panel").getByRole("button", { name: "Make a substation" }).click();

  const makeSubDialog = page.getByRole("dialog", { name: "Add substations" });
  await expect(makeSubDialog.getByRole("radio", { name: "Choose busbars" })).toBeChecked();
  await expect(makeSubDialog).toContainText("4 busbars will be included");
  await makeSubDialog.getByLabel("Name", { exact: true }).fill("SUB10");
  await makeSubDialog.getByRole("button", { name: "Create" }).click();

  await expect(page.locator(".substation-block.ungrouped")).toHaveCount(0);
  await expect(page.locator(".substation-block")).toHaveCount(14);

  const sub1Block = page.locator(".substation-block").filter({ has: page.locator(".substation-block-name", { hasText: /^SUB1$/ }) });
  await expect(sub1Block).toBeVisible();
  await expect(sub1Block).toContainText("11 / 0.4 kV");
  await expect(sub1Block).toContainText("Not checked");

  // Second use of Add substations defaults to Choose busbars (0 selected) and "busbar and what it feeds" requires opt-in to move (item 20)
  await page.locator(".canvas-tags").getByRole("button", { name: "Add substations" }).click();
  const secondAdd = page.getByRole("dialog", { name: "Add substations" });
  await expect(secondAdd.getByRole("radio", { name: "Choose busbars" })).toBeChecked();
  await expect(secondAdd).toContainText("0 busbars will be included");
  await secondAdd.getByRole("radio", { name: "A busbar and what it feeds" }).check();
  await expect(secondAdd).toContainText("will move");
  await expect(secondAdd).toContainText("0 busbars will be included");
  await expect(secondAdd.getByRole("button", { name: "Create" })).toBeDisabled();
  await page.keyboard.press("Escape");

  // Placement tool on overview shows notice and changes nothing; also from a page when overview was last (item 11)
  await page.locator("[data-nav=sld]").click();
  await page.getByRole("button", { name: "Busbar", exact: true }).click();
  await expect(page.locator(".notice")).toContainText("Open a substation or the whole network to add equipment.");

  await page.getByRole("button", { name: "Edit in the data table" }).click();
  await expect(page.locator(".page")).toBeVisible();
  await page.getByRole("button", { name: "Busbar", exact: true }).click();
  await expect(page.getByRole("tab", { name: "Substations" })).toHaveAttribute("aria-selected", "true");
  await expect(page.locator(".notice")).toContainText("Open a substation or the whole network to add equipment.");

  // R on overview does nothing (115)
  await page.locator(".notice").waitFor({ state: "detached", timeout: 10_000 }).catch(() => {});
  await sub1Block.click();
  await page.keyboard.press("r");
  await expect(page.locator(".notice")).toHaveCount(0);

  // Run load flow -> statuses appear on blocks, colour legend updates (items 24, 29)
  await page.keyboard.press("F5");
  await expect(page.locator(".study-status").first()).toContainText(/violation|within|converged/i, { timeout: 30_000 });
  await expect(sub1Block).not.toContainText("Not checked");
  await expect(sub1Block.locator(".substation-block-status")).toHaveAttribute("title", /.+/);

  await page.getByLabel("Colour").selectOption("loading");
  await expect(page.locator(".canvas-legend")).toContainText("Colour: loading");

  // Double-click SUB1 -> opens SUB1 diagram and shows Substations / SUB1 path
  await sub1Block.dblclick();
  await expect(page.getByRole("tab", { name: "SUB1" })).toHaveAttribute("aria-selected", "true");
  const pathNav = page.getByRole("navigation", { name: "Path" });
  await expect(pathNav).toContainText("Substations");
  await expect(pathNav).toContainText("SUB1");
  await expect(page.locator(".react-flow__node")).toHaveCount(14);

  // Select SUB1_04 inside SUB1, return to Substations, press Delete -> refused with notice (item 9)
  await page.locator('.react-flow__node[data-id="SUB1_04"]').click();
  await pathNav.getByRole("button", { name: "Substations" }).click();
  await expect(page.getByRole("tab", { name: "Substations" })).toHaveAttribute("aria-selected", "true");
  await expect(page.locator(".substation-block")).toHaveCount(14);
  await page.keyboard.press("Delete");
  await expect(page.locator(".notice")).toContainText("is inside SUB1. Open SUB1 to delete it.");

  // Keyboard: focusing another block does NOT change selection (112); Space selects; Delete acts on selected block; Undo restores
  const sub2Block = page.locator(".substation-block").filter({ has: page.locator(".substation-block-name", { hasText: /^SUB2$/ }) });
  await sub1Block.click();
  await expect(page.locator(".right-panel")).toContainText("SUB1");
  await sub2Block.focus();
  await expect(page.locator(".right-panel")).toContainText("SUB1");
  await page.keyboard.press("Space");
  await expect(page.locator(".right-panel")).toContainText("SUB2");
  await page.keyboard.press("Delete");
  await expect(page.locator(".substation-block")).toHaveCount(14);
  await expect(page.locator(".substation-block.ungrouped")).toHaveCount(1);
  await page.keyboard.press("Control+z");
  await expect(page.locator(".substation-block")).toHaveCount(14);
  await expect(page.locator(".substation-block.ungrouped")).toHaveCount(0);

  // Ctrl+K chooses equipment while SUB1 has focus -> focuses canvas wrapper, Delete acts on chosen equipment, not SUB1 (114)
  await sub1Block.click();
  await page.keyboard.press("Control+k");
  const cmdInput = page.getByRole("combobox", { name: "Search equipment and commands" });
  await cmdInput.fill("TSUB10");
  await page.keyboard.press("Enter");
  await expect(page.locator(".canvas-wrap")).toBeFocused();
  await expect(page.locator(".right-panel")).toContainText("TSUB10");
  await page.keyboard.press("Delete");
  await expect(page.locator(".substation-block")).toHaveCount(14);
  await expect(page.locator(".notice")).toContainText("is inside SUB10. Open SUB10 to delete it.");

  // Ctrl+K from another opener restores focus to that opener on go()
  const addSubsTag = page.locator(".canvas-tags").getByRole("button", { name: "Add substations" });
  await addSubsTag.focus();
  await page.keyboard.press("Control+k");
  await page.getByRole("combobox", { name: "Search equipment and commands" }).fill("Switch light or dark theme");
  await page.keyboard.press("Enter");
  await expect(addSubsTag).toBeFocused();
  await page.keyboard.press("Control+k");
  await page.getByRole("combobox", { name: "Search equipment and commands" }).fill("Switch light or dark theme");
  await page.keyboard.press("Enter");
  await expect(addSubsTag).toBeFocused();

  // Selecting a block and opening Data page or Coordination hides substation card and prevents invisible Delete (items 10, 12)
  await sub1Block.click();
  await page.getByRole("button", { name: "Edit in the data table" }).click();
  await page.locator(".page h1").click();
  await page.keyboard.press("Delete");
  await page.locator("[data-nav=studies]").click();
  await page.getByRole("button", { name: "Coordination", exact: true }).click();
  await expect(page.locator(".right-panel").getByRole("button", { name: "Remove grouping" })).toHaveCount(0);
  await page.locator("[data-nav=sld]").click();
  await expect(page.locator(".substation-block")).toHaveCount(14);

  // Short circuit with fault busbar inside SUB3 -> marks SUB3 as faulted and draws fault path on outside wires (items 6, 22)
  await page.getByRole("tab", { name: "Whole network" }).click();
  await page.locator('.react-flow__node[data-id="SUB3_04"]').click();
  await page.keyboard.press("F6");
  await expect(page.locator(".study-status").first()).toContainText(/fault|short|violation|within/i, { timeout: 30_000 });
  await page.getByRole("tab", { name: "Substations" }).click();
  const sub3Block = page.locator(".substation-block").filter({ has: page.locator(".substation-block-name", { hasText: /^SUB3$/ }) });
  await expect(sub3Block).toHaveClass(/faulted/);
  await expect(sub3Block).toContainText("Fault");
  await expect(page.locator(".sld-fault")).not.toHaveCount(0);
  await expect(page.locator(".canvas-legend")).toContainText("Fault current path");

  // Double-clicking an ungrouped block that does NOT hold the fault busbar navigates without moving faultBus
  const sub10Block = page.locator(".substation-block").filter({ has: page.locator(".substation-block-name", { hasText: /^SUB10$/ }) });
  await sub10Block.click();
  await page.locator(".right-panel").getByRole("button", { name: "Remove grouping" }).click();
  await expect(page.locator(".substation-block.ungrouped")).toHaveCount(1);
  await page.locator(".substation-block.ungrouped").dblclick();
  await expect(page.getByRole("tab", { name: "Whole network" })).toHaveAttribute("aria-selected", "true");
  await expect(page.locator('.react-flow__node[data-id="SUB3_04"] .sld-bus')).toHaveClass(/faulted/);
  await page.getByRole("tab", { name: "Substations" }).click();
  await expect(sub3Block).toHaveClass(/faulted/);
  await page.keyboard.press("Control+z");
  await expect(page.locator(".substation-block.ungrouped")).toHaveCount(0);

  // SVG export log mentions whole network on overview (item 16)
  await page.locator("[data-nav=reports]").click();
  const [svgDownload] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "SVG", exact: true }).click(),
  ]);
  expect(svgDownload.suggestedFilename()).toMatch(/\.svg$/);
  await page.getByRole("tab", { name: "Log" }).click();
  await expect(page.locator(".dock")).toContainText("whole network");

  // Switch back to build mode, wait for fit animation to finish, move SUB1 block, then undo
  await page.locator("[data-nav=sld]").click();
  const sub1Node = page.locator(".react-flow__node").filter({ has: sub1Block });
  let prevBox = "";
  await expect
    .poll(
      async () => {
        const b = await sub1Node.boundingBox();
        const cur = b ? `${Math.round(b.x)},${Math.round(b.y)},${Math.round(b.width)},${Math.round(b.height)}` : "";
        const stable = cur !== "" && cur === prevBox;
        prevBox = cur;
        return stable;
      },
      { intervals: [120] },
    )
    .toBe(true);
  const beforeTransform = await sub1Node.evaluate((el) => el.style.transform);
  const box = (await sub1Node.boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width / 2 + 90, box.y + box.height / 2 + 60, { steps: 5 });
  await page.mouse.up();
  const afterTransform = await sub1Node.evaluate((el) => el.style.transform);
  expect(afterTransform).not.toBe(beforeTransform);

  await page.keyboard.press("Control+z");
  await expect.poll(() => sub1Node.evaluate((el) => el.style.transform)).toBe(beforeTransform);

  // Select SUB1, ungroup it via Inspector "Remove grouping", then undo
  await sub1Block.click();
  await expect(page.locator(".right-panel")).toContainText("11 / 0.4 kV");
  await page.locator(".right-panel").getByRole("button", { name: "Remove grouping" }).click();
  await expect(page.locator(".substation-block")).toHaveCount(14); // 13 solid + 1 dashed ungrouped
  await expect(page.locator(".substation-block.ungrouped")).toHaveCount(1);

  await page.keyboard.press("Control+z");
  await expect(page.locator(".substation-block")).toHaveCount(14);
  await expect(page.locator(".substation-block.ungrouped")).toHaveCount(0);

  // Busbar tool on Whole network clicking an equipment symbol does not create a busbar on top of it
  await page.getByRole("tab", { name: "Whole network" }).click();
  const busCountBefore = await page.locator(".react-flow__node-bus").count();
  await page.locator("[data-nav=sld]").click();
  await page.getByRole("button", { name: "Busbar", exact: true }).click();
  await page.locator('.react-flow__node-equipment[data-id="T1"]').click();
  await expect(page.locator(".react-flow__node-bus")).toHaveCount(busCountBefore);
  await page.keyboard.press("Escape");
  await page.getByRole("tab", { name: "Substations" }).click();

  // Save round trip keeps substations
  const downloadPromise = page.waitForEvent("download");
  await page.locator(".app-menu > summary", { hasText: "File" }).click();
  await page.locator(".app-menu[open] .menu-dropdown button", { hasText: "Save" }).first().click();
  const download = await downloadPromise;
  const savedPath = testInfo.outputPath("plant-substations.volt.json");
  await download.saveAs(savedPath);

  // Load IEEE 9, then reopen saved file -> Substations tab shows all 14 substations again
  await page.getByRole("button", { name: "Benchmarks" }).or(page.locator("[data-nav=benchmarks]")).first().click();
  await page.getByRole("button", { name: "IEEE 9" }).click();
  await page.getByRole("tab", { name: "Substations" }).click();
  await expect(page.locator(".substation-block")).toHaveCount(0);

  await page.locator('input[type="file"][accept=".json,.volt.json"]').first().setInputFiles(savedPath);
  await expect(page.locator(".project-head")).toContainText(/industrial plant/i, { timeout: 30_000 });
  await page.getByRole("tab", { name: "Substations" }).click();
  await expect(page.locator(".substation-block")).toHaveCount(14);
});

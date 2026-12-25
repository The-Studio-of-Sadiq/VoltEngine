import { expect, test } from "@playwright/test";

test("extra diagrams isolate positions, delete actions, studies, and save round trip", async ({ page }, testInfo) => {
  await page.goto("/");

  // Open the Industrial plant example
  await page.getByRole("button", { name: "Benchmarks" }).or(page.locator("[data-nav=benchmarks]")).first().click();
  await page.getByRole("button", { name: "Industrial plant" }).click();
  await expect(page.locator(".project-head")).toContainText(/industrial plant/i);

  await expect.poll(() => page.locator(".react-flow__node").count()).toBeGreaterThan(15);

  // Create a diagram from "SUB1 11 kV Bus" and everything it supplies
  await page.getByRole("button", { name: "New diagram" }).click();
  const dialog = page.getByRole("dialog", { name: "New diagram" });
  await dialog.getByLabel("Name").fill("Substation 1");
  await dialog.getByRole("radio", { name: "One busbar and everything fed only through it" }).check();
  await dialog.getByLabel("Busbar", { exact: true }).selectOption({ value: "SUB1_11" });
  await dialog.getByRole("button", { name: "Create" }).click();

  await expect(page.getByRole("tab", { name: "Substation 1" })).toHaveAttribute("aria-selected", "true");
  // Should show only SUB1 equipment (5 buses, 1 trafo, 4 loads, 1 PV, 3 motors = 14 nodes)
  await expect(page.locator(".react-flow__node")).toHaveCount(14);
  await expect(page.locator(".canvas-tags")).toContainText("Not shown here:");

  // Drag SUB1_04 on the diagram, then verify Whole network did not move
  await page.getByRole("tab", { name: "Whole network" }).click();
  const wholeSub04 = page.locator('.react-flow__node[data-id="SUB1_04"]');
  await expect(wholeSub04).toBeVisible();
  const wholeBefore = await wholeSub04.evaluate((el) => el.style.transform);

  await page.getByRole("tab", { name: "Substation 1" }).click();
  const node = page.locator('.react-flow__node[data-id="SUB1_04"]');
  await expect(node).toBeVisible();
  const box = (await node.boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width / 2 + 80, box.y + box.height / 2 + 60, { steps: 5 });
  await page.mouse.up();
  const diagAfter = await node.evaluate((el) => el.style.transform);

  await page.getByRole("tab", { name: "Whole network" }).click();
  await expect(wholeSub04).toBeVisible();
  const wholeAfter = await wholeSub04.evaluate((el) => el.style.transform);
  expect(wholeAfter).toBe(wholeBefore);

  // Back to Substation 1: position stayed where dragged
  await page.getByRole("tab", { name: "Substation 1" }).click();
  await expect.poll(() => page.locator('.react-flow__node[data-id="SUB1_04"]').evaluate((el) => el.style.transform)).toBe(diagAfter);

  // Select a load on the diagram and press Delete -> removed from diagram, still in network
  await page.locator('.react-flow__node[data-id="L_SUB1_1"]').click();
  await expect(page.locator(".right-panel").getByRole("button", { name: "Remove from diagram" })).toBeVisible();
  await expect(page.locator(".right-panel").getByRole("button", { name: "Delete from network" })).toBeVisible();
  await page.keyboard.press("Delete");
  await expect(page.locator('.react-flow__node[data-id="L_SUB1_1"]')).toHaveCount(0);
  await expect(page.locator(".react-flow__node")).toHaveCount(13);

  // Still in the network (Whole network still has it)
  await page.getByRole("tab", { name: "Whole network" }).click();
  await expect(page.locator('.react-flow__node[data-id="L_SUB1_1"]')).toHaveCount(1);

  // Back to Substation 1: Delete from network on PV_SUB1 removes it from network; undo restores it
  await page.getByRole("tab", { name: "Substation 1" }).click();
  await page.locator('.react-flow__node[data-id="PV_SUB1"]').click();
  await page.locator(".right-panel").getByRole("button", { name: "Delete from network" }).click();
  await expect(page.locator('.react-flow__node[data-id="PV_SUB1"]')).toHaveCount(0);

  await page.getByRole("tab", { name: "Whole network" }).click();
  await expect(page.locator('.react-flow__node[data-id="PV_SUB1"]')).toHaveCount(0);

  // Undo restores PV_SUB1
  await page.keyboard.press("Control+z");
  await expect(page.locator('.react-flow__node[data-id="PV_SUB1"]')).toHaveCount(1);
  await expect(page.getByRole("tab", { name: "Whole network" })).toHaveAttribute("aria-selected", "true");

  // Delete pressed after clicking blank dialog space changes nothing and Escape returns focus (18)
  await page.getByRole("tab", { name: "Substation 1" }).click();
  await page.locator('.react-flow__node[data-id="L_SUB1_2"]').click();
  await page.getByRole("button", { name: "Diagram Substation 1 actions" }).click();
  await page.getByRole("menuitem", { name: "Rename" }).click();
  const renameDialog = page.getByRole("dialog", { name: "Rename diagram" });
  await renameDialog.locator(".diagram-dialog-head").click();
  await page.keyboard.press("Delete");
  await page.keyboard.press("Escape");
  await expect(page.getByRole("button", { name: "Diagram Substation 1 actions" })).toBeFocused();
  await expect(page.locator('.react-flow__node[data-id="L_SUB1_2"]')).toHaveCount(1);

  // Drawing a cable on Substation 1 and undoing stays on Substation 1
  const clickBar = async (id: string) => { // near its left end, away from the wires
    const bar = (await page.locator(`.react-flow__node[data-id="${id}"] .sld-bar`).boundingBox())!;
    await page.mouse.click(bar.x + 6, bar.y + bar.height / 2);
  };
  const wiresBefore = await page.locator(".sld-wire").count();
  await page.locator("[data-nav=sld]").click();
  await page.getByRole("button", { name: "Feeder", exact: true }).click();
  await clickBar("SUB1_11");
  await clickBar("SUB1_04");
  await expect(page.locator(".sld-wire")).toHaveCount(wiresBefore + 1);
  await page.keyboard.press("Control+z");
  await expect(page.locator(".sld-wire")).toHaveCount(wiresBefore);
  await expect(page.getByRole("tab", { name: "Substation 1" })).toHaveAttribute("aria-selected", "true");

  // Selecting an element not on Substation 1 and pressing Delete shows notice and changes nothing (13)
  await page.locator(".tree-filter").fill("L_SUB2_1");
  await page.locator('.tree-row[data-id="L_SUB2_1"]').click();
  await expect(page.locator(".right-panel").getByRole("button", { name: "Remove from diagram" })).toBeDisabled();
  await expect(page.locator(".right-panel").getByRole("button", { name: "Rotate" })).toBeDisabled();
  await page.keyboard.press("Delete");
  await expect(page.locator(".notice")).toContainText("is not on this diagram.");
  await expect(page.locator(".react-flow__node")).toHaveCount(13);
  await page.locator(".tree-filter").fill("");

  // When a full page is open instead of the drawing, Edit menu shows Delete rather than Remove from diagram (13)
  await page.getByRole("button", { name: "Edit in the data table" }).click();
  await page.locator(".app-menu > summary", { hasText: "Edit" }).click();
  await expect(page.locator(".app-menu[open] .menu-dropdown button", { hasText: "Remove from diagram" })).toHaveCount(0);
  await expect(page.locator(".app-menu[open] .menu-dropdown button", { hasText: /^Delete/ })).toBeVisible();
  await page.keyboard.press("Escape");
  await page.locator("[data-nav=sld]").click();

  // Run load flow and verify results appear on the diagram
  await page.getByRole("tab", { name: "Substation 1" }).click();
  await page.keyboard.press("F5");
  await expect(page.locator(".study-status").first()).toContainText(/violation|within|converged/i, { timeout: 30_000 });
  await expect(page.locator('.react-flow__node[data-id="SUB1_04"]')).toContainText(/pu/);

  // Drawing exports use the diagram on screen
  await page.locator("[data-nav=reports]").click();
  for (const format of ["SVG", "PNG", "PDF", "DXF"]) {
    const [file] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: format, exact: true }).click()]);
    expect(file.suggestedFilename()).toMatch(/substation-1/);
  }

  // Save round trip keeps the extra diagram
  const downloadPromise = page.waitForEvent("download");
  await page.locator(".app-menu > summary", { hasText: "File" }).click();
  await page.locator(".app-menu[open] .menu-dropdown button", { hasText: "Save" }).first().click();
  const download = await downloadPromise;
  const savedPath = testInfo.outputPath("plant-diagrams.volt.json");
  await download.saveAs(savedPath);

  // Reset to Whole network then reopen saved file -> Substation 1 tab returns
  await page.getByRole("button", { name: "Benchmarks" }).or(page.locator("[data-nav=benchmarks]")).first().click();
  await page.getByRole("button", { name: "IEEE 9" }).click();
  await expect(page.getByRole("tab", { name: "Substation 1" })).toHaveCount(0, { timeout: 30_000 });

  await page.locator('input[type="file"][accept=".json,.volt.json"]').first().setInputFiles(savedPath);
  await expect(page.getByRole("tab", { name: "Substation 1" })).toBeVisible({ timeout: 30_000 });
});

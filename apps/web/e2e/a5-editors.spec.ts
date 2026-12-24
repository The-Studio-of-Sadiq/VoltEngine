import { expect, test, type Locator, type Page } from "@playwright/test";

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

async function openStep(page: Page, label: string): Promise<void> {
  const step = page.locator(".step-row", { hasText: label });
  if ((await step.getAttribute("aria-expanded")) !== "true") await step.click();
}

async function openEditor(page: Page, nodeId: string): Promise<Locator> {
  await page.locator(`.react-flow__node[data-id="${nodeId}"] .sld-hit`).click();
  await page.getByRole("button", { name: "Open editor" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.waitFor({ timeout: 30_000 });
  return dialog;
}

test("PV editor applies an inverter and undo restores the draft", async ({ page }) => {
  await gotoApp(page);
  await expect(page.locator(".solver-chip")).toContainText("Solver ready", { timeout: 60_000 });

  const dialog = await openEditor(page, "pv-1");
  await dialog.getByRole("button", { name: "Choose from catalogue" }).click();

  const radio = dialog.getByRole("radio", { name: /SUN2000-100KTL-M1 \(400V\)/ });
  await expect(radio).toBeVisible({ timeout: 30_000 });
  await radio.check();
  await expect(dialog.getByText(/maximum output current/i)).toBeVisible();
  await expect(dialog.getByText(/Changed from catalogue/)).toBeVisible();
  await dialog.getByRole("button", { name: "Use this type" }).click();

  const expectedMva = (Math.sqrt(3) * 400 * 160.4) / 1_000_000;
  await expect(dialog.locator("#pv-f-p_mw")).toHaveValue(expectedMva.toFixed(6));
  await expect(dialog.locator("#pv-f-sn_mva")).toHaveValue(expectedMva.toFixed(6));
  await expect(dialog.getByText(/Changed from catalogue/)).toHaveCount(0);

  await dialog.getByRole("button", { name: "Save changes" }).click();
  await expect(dialog).toBeHidden();

  await page.keyboard.press("Escape");
  await page.keyboard.press("Control+z");

  const reopened = await openEditor(page, "pv-1");
  await expect(reopened.locator("#pv-f-p_mw")).toHaveValue("0.12");
  await expect(reopened.locator("#pv-f-sn_mva")).toHaveValue("0.15");
  await expect(reopened.getByText("Rooftop PV 150 kWp")).toBeVisible();
  await page.keyboard.press("Escape");
});

test("PV fault contribution changes the fault current", async ({ page }) => {
  await gotoApp(page);
  await expect(page.locator(".solver-chip")).toContainText("Solver ready", { timeout: 60_000 });

  const dialog = await openEditor(page, "pv-1");
  await dialog.getByRole("tab", { name: "Short circuit" }).click();
  await dialog.locator("#pv-f-k_sc").fill("2");
  await dialog.getByRole("tab", { name: "Results" }).click();
  await expect(dialog.getByText("433 A")).toBeVisible();

  await dialog.getByRole("tab", { name: "Short circuit" }).click();
  await dialog.locator("#pv-f-k_sc").fill("1.2");
  await dialog.getByRole("tab", { name: "Results" }).click();
  await expect(dialog.getByText("260 A")).toBeVisible();
  await page.keyboard.press("Escape");
});

test("shunt editor names the reactive direction for capacitors and reactors", async ({ page }) => {
  await gotoApp(page);
  await expect(page.locator(".solver-chip")).toContainText("Solver ready", { timeout: 60_000 });

  await page.locator(".tool-menu > summary", { hasText: "More" }).click();
  await page.locator('.tool-menu [data-kind="shunt"]').click();
  await page.locator('.react-flow__node[data-id="bus-04kv"] .sld-hit').click();
  const shuntNode = page.locator('.react-flow__node[data-id^="shunt-"]');
  await shuntNode.locator(".sld-hit").click();
  await page.getByRole("button", { name: "Open editor" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.waitFor({ timeout: 30_000 });

  await dialog.getByRole("tab", { name: "Results" }).click();
  await expect(dialog.getByText(/Supplies .* Mvar/)).toBeVisible();

  await dialog.getByRole("tab", { name: "Rating" }).click();
  await dialog.locator("#shunt-f-q_mvar").fill("0.5");
  await dialog.getByRole("tab", { name: "Results" }).click();
  await expect(dialog.getByText(/Absorbs 0\.5/)).toBeVisible();
});

test("storage editor reports hours at the present power", async ({ page }) => {
  await gotoApp(page);
  await expect(page.locator(".solver-chip")).toContainText("Solver ready", { timeout: 60_000 });

  await page.locator(".tool-menu > summary", { hasText: "More" }).click();
  await page.locator('.tool-menu [data-kind="storage"]').click();
  await page.locator('.react-flow__node[data-id="bus-11kv"] .sld-hit').click();
  const storageNode = page.locator('.react-flow__node[data-id^="storage-"]');
  await storageNode.locator(".sld-hit").click();
  await page.getByRole("button", { name: "Open editor" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.waitFor({ timeout: 30_000 });

  await dialog.getByRole("tab", { name: "Results" }).click();
  const hoursFact = dialog.locator(".fact").filter({ hasText: "Hours at present power" });
  await expect(hoursFact).toContainText("Not calculated");

  await dialog.getByRole("tab", { name: "Rating" }).click();
  await dialog.locator("#storage-f-p_mw").fill("0.05");
  await dialog.getByRole("tab", { name: "Results" }).click();
  await expect(hoursFact).toContainText("20.00 h");
});

test("bus editor warns about a mismatched transformer winding and clears when corrected", async ({ page }) => {
  await gotoApp(page);
  await expect(page.locator(".solver-chip")).toContainText("Solver ready", { timeout: 60_000 });

  const dialog = await openEditor(page, "bus-04kv");
  const warning = /LV rating 0\.415 kV differs from this busbar's 0\.4 kV\./;
  await dialog.getByRole("tab", { name: "Results" }).click();
  await expect(dialog.getByRole("tabpanel").getByText(warning)).toBeVisible();

  await dialog.getByRole("tab", { name: "Rating" }).click();
  await dialog.locator("#bus-f-vn_kv").fill("0.415");
  await dialog.getByRole("tab", { name: "Results" }).click();
  await expect(dialog.getByRole("tabpanel").getByText(warning)).toHaveCount(0);
  await page.keyboard.press("Escape");
});
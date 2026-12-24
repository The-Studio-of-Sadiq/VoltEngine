import { expect, test, type Page } from "@playwright/test";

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

async function openLine(page: Page) {
  await page.locator('.sld-wire-hit[data-element="cbl-mcc"]').dblclick({ force: true });
  const editor = page.getByRole("dialog", { name: /Feeder to MCC-1/ });
  await editor.waitFor({ timeout: 30_000 });
  return editor;
}

async function openStep(page: Page, label: string): Promise<void> {
  const step = page.locator(".step-row", { hasText: label });
  if ((await step.getAttribute("aria-expanded")) !== "true") await step.click();
}

test("cable editor: tabs, datasheet basis, catalogue apply, save and undo", async ({ page }) => {
  await gotoApp(page);
  await expect(page.locator(".solver-chip")).toContainText("Solver ready", { timeout: 60_000 });

  const editor = await openLine(page);
  await expect(editor.getByRole("tab", { name: "General" })).toBeVisible();
  await expect(editor.getByRole("tab", { name: "Electrical" })).toBeVisible();
  await expect(editor.getByRole("tab", { name: "Short circuit" })).toBeVisible();
  await expect(editor.getByRole("tab", { name: "Reliability" })).toBeVisible();
  await expect(editor.getByRole("tab", { name: "Results" })).toBeVisible();
  await expect(editor.getByText("In service").first()).toBeVisible();

  await editor.getByRole("button", { name: "Choose from catalogue" }).click();
  await expect(editor.getByRole("radio").first()).toBeVisible();
  expect(await editor.getByLabel("Rated voltage").locator("option").allTextContents()).toContain("1 kV");
  await editor.getByRole("checkbox", { name: /Only types that fit the line voltage/ }).uncheck();
  await expect(editor.getByRole("radio")).toHaveCount(109);

  await editor.getByRole("radio", { name: /3x240\+120/ }).first().check();
  await expect(editor.getByLabel("Cable rating basis")).toBeVisible();
  await editor.getByLabel("Cable rating basis").selectOption("Air");
  await expect(editor.getByText(/chosen 0\.402 kA/)).toBeVisible();
  await expect(editor.getByText(/Ground 325 A \/ air 402 A/)).toBeVisible();

  await editor.getByRole("button", { name: "Use this type" }).click();
  await editor.getByRole("tab", { name: "Electrical" }).click();
  await expect(editor.locator("#cl-f-max_i_ka")).toHaveValue("0.402");
  await expect(editor.getByText("Changed from catalogue")).toHaveCount(0);

  await editor.getByRole("button", { name: "Save changes" }).click();
  await expect(editor).toHaveCount(0);

  const reopened = await openLine(page);
  await reopened.getByRole("tab", { name: "Electrical" }).click();
  await expect(reopened.locator("#cl-f-max_i_ka")).toHaveValue("0.402");
  await expect(reopened.getByText("Changed from catalogue")).toHaveCount(0);
  await page.keyboard.press("Escape");

  await page.keyboard.press("Control+z");
  const undone = await openLine(page);
  await undone.getByRole("tab", { name: "Electrical" }).click();
  await expect(undone.locator("#cl-f-max_i_ka")).toHaveValue("0.535");
  await page.keyboard.press("Escape");
});

test("cable editor: a longer line changes the voltage drop and undo restores it", async ({ page }) => {
  await gotoApp(page);
  await expect(page.locator(".solver-chip")).toContainText("Solver ready", { timeout: 60_000 });
  await openStep(page, "Busbars");
  await page.locator(".primary-button").first().click();
  await expect(page.locator(".study-status")).toContainText("converged", { timeout: 60_000 });

  const readVoltage = async () =>
    Number((await page.locator('.tree-row[data-id="bus-04kv"] .v').textContent() ?? "").replace(/[^\d.]/g, ""));
  const before = await readVoltage();

  const editor = await openLine(page);
  await editor.locator("#cl-f-length_km").fill("2");
  await editor.getByRole("button", { name: "Save changes" }).click();
  await expect(editor).toHaveCount(0);

  await page.locator(".primary-button").first().click();
  await expect(page.locator(".study-status")).toContainText("converged", { timeout: 60_000 });
  const after = await readVoltage();
  expect(after).not.toBeCloseTo(before, 3);

  await page.keyboard.press("Control+z");
  await page.locator(".primary-button").first().click();
  await expect(page.locator(".study-status")).toContainText("converged", { timeout: 60_000 });
  expect(await readVoltage()).toBeCloseTo(before, 3);
});
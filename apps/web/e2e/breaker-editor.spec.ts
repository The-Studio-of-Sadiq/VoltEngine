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

async function openSwitch(page: Page) {
  await page.locator('.sld-switch[data-element="cb-mcc"]').click({ force: true });
  await page.getByRole("button", { name: "Open editor" }).click();
  const editor = page.getByRole("dialog", { name: /MCCB 630A/ });
  await editor.waitFor({ timeout: 30_000 });
  return editor;
}

async function runStudies(page: Page): Promise<void> {
  await page.getByRole("button", { name: "Load Flow", exact: true }).click();
  await page.locator(".primary-button").first().click();
  await expect(page.locator(".study-status")).toContainText("converged", { timeout: 60_000 });
  await page.keyboard.press("F6");
  await expect(page.locator(".study-status")).toContainText("Short circuit converged", { timeout: 60_000 });
}

test("breaker editor: a breaker below the fault level fails the duty, and undo restores it", async ({ page }) => {
  await gotoApp(page);
  await expect(page.locator(".solver-chip")).toContainText("Solver ready", { timeout: 60_000 });
  await runStudies(page);

  const editor = await openSwitch(page);
  await expect(editor.getByRole("tab", { name: "General" })).toBeVisible();
  await expect(editor.getByRole("tab", { name: "Ratings" })).toBeVisible();
  await expect(editor.getByRole("tab", { name: "Reliability" })).toBeVisible();
  await expect(editor.getByRole("tab", { name: "Results" })).toBeVisible();

  await editor.getByRole("tab", { name: "Ratings" }).click();
  await expect(editor.locator("#sw-f-rated_breaking_ka")).toHaveValue("36");
  await editor.locator("#sw-f-rated_breaking_ka").fill("0.1");
  await editor.getByRole("button", { name: "Save changes" }).click();
  await expect(editor).toHaveCount(0);

  await runStudies(page);

  const reopened = await openSwitch(page);
  await reopened.getByRole("tab", { name: "Results" }).click();
  await expect(reopened.getByText("Duty exceeded")).toBeVisible();
  await page.keyboard.press("Escape");

  await page.keyboard.press("Control+z");
  await runStudies(page);

  const undone = await openSwitch(page);
  await undone.getByRole("tab", { name: "Ratings" }).click();
  await expect(undone.locator("#sw-f-rated_breaking_ka")).toHaveValue("36");
  await undone.getByRole("tab", { name: "Results" }).click();
  await expect(undone.getByText(/Duty exceeded/)).toHaveCount(0);
});

test("breaker editor: a transformer LV breaker uses the LV current in Results", async ({ page }) => {
  await gotoApp(page);
  await expect(page.locator(".solver-chip")).toContainText("Solver ready", { timeout: 60_000 });
  await runStudies(page);

  await page.locator('.sld-switch[data-element="cb-tr1-lv"]').click({ force: true });
  await page.getByRole("button", { name: "Open editor" }).click();
  const editor = page.getByRole("dialog", { name: /ACB 1600A/ });
  await editor.waitFor({ timeout: 30_000 });
  await editor.getByRole("tab", { name: "Results" }).click();
  await expect(editor.getByText("824 A")).toBeVisible();
  await expect(editor.getByText(/5[12]%/)).toBeVisible();
});

test("breaker editor: a range record needs a rating inside its range", async ({ page }) => {
  await gotoApp(page);
  await expect(page.locator(".solver-chip")).toContainText("Solver ready", { timeout: 60_000 });

  const editor = await openSwitch(page);
  await editor.getByRole("button", { name: "Choose from catalogue" }).click();
  const fitVoltages = editor.getByRole("checkbox", { name: /Only types that fit the busbar voltage/ });
  await expect(fitVoltages).toBeChecked();
  await fitVoltages.uncheck();

  const radio = editor.getByRole("radio", { name: /160-250 A MCCB Tmax XT4/ });
  await expect(radio).toBeVisible({ timeout: 30_000 });
  await radio.check();

  const rating = editor.getByLabel("Rated current in amperes");
  await expect(rating).toBeVisible();
  await expect(editor.getByRole("button", { name: "Use this type" })).toBeDisabled();
  await expect(editor.getByText(/between 160 and 250 A/)).toBeVisible();

  await rating.fill("150");
  await expect(editor.getByRole("button", { name: "Use this type" })).toBeDisabled();
  await expect(editor.getByText(/between 160 and 250 A/)).toBeVisible();

  await rating.fill("200");
  await expect(editor.getByRole("button", { name: "Use this type" })).toBeEnabled();
  await editor.getByRole("button", { name: "Use this type" }).click();

  const applied = page.getByRole("dialog");
  await expect(applied.getByRole("tab", { name: "Ratings" })).toBeVisible();
  await applied.getByRole("tab", { name: "Ratings" }).click();
  await expect(applied.locator("#sw-f-rated_current_a")).toHaveValue("200");
  await applied.getByRole("tab", { name: "General" }).click();
  await expect(applied.locator("#sw-f-name")).toHaveValue("MCCB 630A");
  await applied.getByRole("button", { name: "Save changes" }).click();
  await expect(applied).toHaveCount(0);
});
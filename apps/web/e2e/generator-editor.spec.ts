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

async function placeGenerator(page: Page): Promise<void> {
  await page.locator(".tool-menu > summary", { hasText: "More" }).click();
  await page.locator('.tool-menu [data-kind="generator"]').click();
  await page.locator('.react-flow__node[data-id="bus-mcc"] .sld-hit').click();
}

async function openGeneratorEditor(page: Page) {
  await page.locator(".tree-row", { hasText: "Generator" }).first().click();
  await page.getByRole("button", { name: "Open editor" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.waitFor({ timeout: 30_000 });
  return dialog;
}

async function runSc(page: Page): Promise<void> {
  await page.locator('.main-nav [data-nav="sc"]').click();
  await page.keyboard.press("F6");
  await expect(page.locator(".study-status")).toContainText("Short circuit converged", { timeout: 60_000 });
}

function busIkss(page: Page): Promise<string | null> {
  return page.locator('.page tr[data-id="bus-mcc"] td').nth(2).textContent();
}

test("generator editor: changing X''d changes the fault current", async ({ page }) => {
  await gotoApp(page);
  await expect(page.locator(".solver-chip")).toContainText("Solver ready", { timeout: 60_000 });
  await placeGenerator(page);

  const editor = await openGeneratorEditor(page);
  await editor.getByRole("tab", { name: "Rating" }).click();
  await editor.locator("#gen-f-sn_mva").fill("25");
  await editor.locator("#gen-f-vn_kv").fill("0.4");
  await editor.getByRole("tab", { name: "Short circuit" }).click();
  await editor.locator("#gen-f-xdss_pu").fill("0.15");
  await editor.getByRole("button", { name: "Save changes" }).click();
  await expect(editor).toHaveCount(0);

  await runSc(page);
  const first = Number((await busIkss(page)) ?? "0");
  expect(first).toBeGreaterThan(0);
  await page.getByRole("button", { name: "Back to diagram" }).click();

  const reopened = await openGeneratorEditor(page);
  await reopened.getByRole("tab", { name: "Short circuit" }).click();
  await reopened.locator("#gen-f-xdss_pu").fill("0.3");
  await reopened.getByRole("button", { name: "Save changes" }).click();
  await expect(reopened).toHaveCount(0);

  await runSc(page);
  const second = Number((await busIkss(page)) ?? "0");
  expect(second).toBeLessThan(first * 0.95);
});

test("generator editor: reversed reactive limits show a warning", async ({ page }) => {
  await gotoApp(page);
  await expect(page.locator(".solver-chip")).toContainText("Solver ready", { timeout: 60_000 });
  await placeGenerator(page);

  const editor = await openGeneratorEditor(page);
  await editor.getByRole("tab", { name: "Reactive limits" }).click();
  await editor.locator("#gen-f-min_q_mvar").fill("10");
  await editor.locator("#gen-f-max_q_mvar").fill("5");
  await expect(
    editor.getByText("Minimum reactive power must be below the maximum reactive power."),
  ).toBeVisible();
});
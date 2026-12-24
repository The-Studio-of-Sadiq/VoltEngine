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

test("load editor: scaling changes apparent power", async ({ page }) => {
  await gotoApp(page);
  await expect(page.locator(".solver-chip")).toContainText("Solver ready", { timeout: 60_000 });

  await page.locator('.palette-item[data-kind="load"]').click();
  await page.locator('.react-flow__node[data-id="bus-mcc"] .sld-hit').click();
  await page.getByRole("button", { name: "Open editor" }).click();
  const editor = page.getByRole("dialog", { name: /Load/ });
  await editor.waitFor({ timeout: 30_000 });

  await editor.getByRole("tab", { name: "Results" }).click();
  await expect(editor.getByText("0.1044 MVA")).toBeVisible();

  await editor.getByRole("tab", { name: "Rating" }).click();
  await editor.locator("#load-f-scaling").fill("2");
  await editor.getByRole("tab", { name: "Results" }).click();
  await expect(editor.getByText("0.2088 MVA")).toBeVisible();
});
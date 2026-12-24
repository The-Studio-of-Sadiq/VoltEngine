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

test("motor editor: changing locked-rotor current updates the starting current", async ({ page }) => {
  await gotoApp(page);
  await expect(page.locator(".solver-chip")).toContainText("Solver ready", { timeout: 60_000 });

  await page.locator('.palette-item[data-kind="motor"]').click();
  await page.locator('.react-flow__node[data-id="bus-mcc"] .sld-hit').click();
  await page.getByRole("button", { name: "Open editor" }).click();
  const editor = page.getByRole("dialog", { name: /Motor/ });
  await editor.waitFor({ timeout: 30_000 });

  await editor.getByRole("tab", { name: "Results" }).click();
  await expect(editor.getByText("1.07 kA")).toBeVisible();

  await editor.getByRole("tab", { name: "Starting and short circuit" }).click();
  await editor.locator("#motor-f-lrc_pu").fill("8");
  await editor.getByRole("tab", { name: "Results" }).click();
  await expect(editor.getByText("1.43 kA")).toBeVisible();
});
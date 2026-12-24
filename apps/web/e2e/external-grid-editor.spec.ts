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

test("external grid editor: shows and updates max/min fault current", async ({ page }) => {
  await gotoApp(page);
  await expect(page.locator(".solver-chip")).toContainText("Solver ready", { timeout: 60_000 });

  await page.locator('.react-flow__node[data-id="grid"]').click({ force: true });
  await page.getByRole("button", { name: "Open editor" }).click();
  const editor = page.getByRole("dialog", { name: /11 kV Grid Infeed/ });
  await editor.waitFor({ timeout: 30_000 });

  await editor.getByRole("tab", { name: "Results" }).click();
  await expect(editor.getByText("13.12 kA")).toBeVisible();
  await expect(editor.getByText("7.87 kA")).toBeVisible();

  await editor.getByRole("tab", { name: "Rating" }).click();
  await editor.locator("#ext-f-s_sc_min_mva").fill("100");
  await editor.getByRole("tab", { name: "Results" }).click();
  await expect(editor.getByText("5.25 kA")).toBeVisible();
});